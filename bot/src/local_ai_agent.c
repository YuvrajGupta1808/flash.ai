/**
 * @file local_ai_agent.c
 * @brief Local HTTP-based AI agent with continuous streaming
 * 
 * Implements continuous audio streaming and response polling for natural conversation.
 */

#include "tuya_cloud_types.h"
#include "tkl_memory.h"
#include "tal_api.h"
#include "http_client_interface.h"
#include "tuya_config.h"
#include "ai_audio.h"
#include "tdl_audio_manage.h"

/***********************************************************
************************macro define************************
***********************************************************/
#define RESPONSE_POLL_INTERVAL_MS 1000  /* Poll every 1 second for responses */

/***********************************************************
***********************typedef define***********************
***********************************************************/
typedef struct {
    AI_AGENT_CBS_T cbs;
    uint32_t audio_len;
    uint8_t is_uploading;
    uint8_t continuous_mode;
    THREAD_HANDLE response_poll_thread;
    uint8_t should_stop_polling;
} LOCAL_AI_AGENT_T;

/***********************************************************
***********************variable define**********************
***********************************************************/
static LOCAL_AI_AGENT_T sg_local_ai = {0};

/***********************************************************
***********************function define**********************
***********************************************************/

/* External functions */
extern uint8_t local_http_is_connected(void);
extern AI_AUDIO_STATE_E ai_audio_get_state(void);

/* Forward declarations */
static void __continuous_response_poll_thread(void *arg);
static void __play_pcm_audio(const uint8_t *pcm_data, size_t pcm_len);
static OPERATE_RET __send_audio_chunk_to_server(uint8_t *data, uint32_t len);
static OPERATE_RET __signal_audio_stream_end(void);
static OPERATE_RET __start_continuous_mode(void);

/* Audio handle for direct PCM playback */
static TDL_AUDIO_HANDLE_T sg_audio_hdl = NULL;

/**
 * @brief Send individual audio chunk to server immediately
 */
static OPERATE_RET __send_audio_chunk_to_server(uint8_t *data, uint32_t len)
{
    if (!local_http_is_connected() || len == 0) {
        return OPRT_COM_ERROR;
    }

    /* Build multipart/form-data for this chunk */
    const char *boundary = "----TuyaAudioChunk";
    char header_part[256];
    snprintf(header_part, sizeof(header_part),
        "--%s\r\n"
        "Content-Disposition: form-data; name=\"chunk\"; filename=\"audio.pcm\"\r\n"
        "Content-Type: application/octet-stream\r\n\r\n",
        boundary);
    
    char footer_part[64];
    snprintf(footer_part, sizeof(footer_part), "\r\n--%s--\r\n", boundary);

    size_t total_len = strlen(header_part) + len + strlen(footer_part);
    uint8_t *body = tal_malloc(total_len);
    if (!body) {
        return OPRT_MALLOC_FAILED;
    }

    size_t offset = 0;
    memcpy(body + offset, header_part, strlen(header_part));
    offset += strlen(header_part);
    memcpy(body + offset, data, len);
    offset += len;
    memcpy(body + offset, footer_part, strlen(footer_part));

    char content_type[80];
    snprintf(content_type, sizeof(content_type), "multipart/form-data; boundary=%s", boundary);

    http_client_header_t headers[] = {
        {.key = "Content-Type", .value = content_type},
        {.key = "X-Audio-Stream", .value = "chunk"},
    };

    http_client_response_t http_response = {0};
    http_client_status_t status = http_client_request(
        &(const http_client_request_t){
            .host = LOCAL_SERVER_HOST,
            .port = LOCAL_SERVER_PORT,
            .method = "POST",
            .path = "/audio",
            .headers = headers,
            .headers_count = 2,
            .body = body,
            .body_length = total_len,
            .timeout_ms = 3000},
        &http_response);

    tal_free(body);

    if (HTTP_CLIENT_SUCCESS != status) {
        http_client_free(&http_response);
        return OPRT_COM_ERROR;
    }

    http_client_free(&http_response);
    return OPRT_OK;
}

/**
 * @brief Signal end of audio stream to server
 */
static OPERATE_RET __signal_audio_stream_end(void)
{
    if (!local_http_is_connected()) {
        return OPRT_COM_ERROR;
    }

    PR_NOTICE("Signaling end of audio stream, total: %d bytes", sg_local_ai.audio_len);

    http_client_header_t headers[] = {
        {.key = "X-Audio-Stream", .value = "end"},
    };

    http_client_response_t http_response = {0};
    http_client_status_t status = http_client_request(
        &(const http_client_request_t){
            .host = LOCAL_SERVER_HOST,
            .port = LOCAL_SERVER_PORT,
            .method = "POST",
            .path = "/audio",
            .headers = headers,
            .headers_count = 1,
            .body = NULL,
            .body_length = 0,
            .timeout_ms = HTTP_REQUEST_TIMEOUT_MS},
        &http_response);

    if (HTTP_CLIENT_SUCCESS != status) {
        PR_ERR("Failed to signal audio stream end: %d", status);
        http_client_free(&http_response);
        return OPRT_COM_ERROR;
    }

    PR_NOTICE("Audio stream end signaled, response: %d", http_response.status_code);
    http_client_free(&http_response);
    return OPRT_OK;
}

/**
 * @brief Play PCM audio directly
 */
static void __play_pcm_audio(const uint8_t *pcm_data, size_t pcm_len)
{
    PR_NOTICE("Playing %d bytes of 16kHz PCM audio...", (int)pcm_len);
    
    if (sg_audio_hdl == NULL) {
        OPERATE_RET rt = tdl_audio_find(AUDIO_CODEC_NAME, &sg_audio_hdl);
        if (rt != OPRT_OK || sg_audio_hdl == NULL) {
            PR_ERR("Failed to find audio device: %d", rt);
            return;
        }
        PR_DEBUG("Audio device found");
    }
    
    ai_audio_player_stop();
    
    const size_t CHUNK_SIZE = 3200;
    size_t offset = 0;
    
    while (offset < pcm_len) {
        AI_AUDIO_STATE_E current_state = ai_audio_get_state();
        if (current_state == AI_AUDIO_STATE_LISTEN) {
            PR_NOTICE("Playback interrupted by voice input");
            tdl_audio_play_stop(sg_audio_hdl);
            break;
        }
        
        size_t chunk_len = (pcm_len - offset > CHUNK_SIZE) ? CHUNK_SIZE : (pcm_len - offset);
        
        OPERATE_RET rt = tdl_audio_play(sg_audio_hdl, (uint8_t *)(pcm_data + offset), chunk_len);
        if (rt != OPRT_OK) {
            PR_ERR("Failed to play audio chunk: %d", rt);
            break;
        }
        
        offset += chunk_len;
        tal_system_sleep(90);
    }
    
    PR_NOTICE("PCM playback complete (played %d/%d bytes)", (int)offset, (int)pcm_len);
}

/**
 * @brief Continuous response polling thread
 * Mic stays open - just poll for responses and play them
 */
static void __continuous_response_poll_thread(void *arg)
{
    (void)arg;
    PR_NOTICE("=== Continuous response polling thread started ===");
    
    while (!sg_local_ai.should_stop_polling) {
        if (!local_http_is_connected()) {
            tal_system_sleep(1000);
            continue;
        }
        
        http_client_response_t http_response = {0};
        http_client_status_t status = http_client_request(
            &(const http_client_request_t){
                .host = LOCAL_SERVER_HOST,
                .port = LOCAL_SERVER_PORT,
                .method = "GET",
                .path = "/response",
                .timeout_ms = 2000},
            &http_response);
        
        if (HTTP_CLIENT_SUCCESS == status && http_response.body && http_response.body_length > 100) {
            PR_NOTICE("=== Received AI response: %d bytes ===", http_response.body_length);
            
            /* Play the response - mic stays open, will continue sending audio */
            __play_pcm_audio(http_response.body, http_response.body_length);
        }
        
        http_client_free(&http_response);
        tal_system_sleep(RESPONSE_POLL_INTERVAL_MS);
    }
    
    PR_NOTICE("=== Continuous response polling thread stopped ===");
}

/**
 * @brief Start continuous mode
 */
static OPERATE_RET __start_continuous_mode(void)
{
    if (sg_local_ai.continuous_mode) {
        return OPRT_OK;
    }
    
    sg_local_ai.continuous_mode = 1;
    sg_local_ai.should_stop_polling = 0;
    
    THREAD_CFG_T thread_cfg = {
        .stackDepth = 4096,
        .priority = THREAD_PRIO_2,
        .thrdname = "ai_poll"
    };
    
    OPERATE_RET rt = tal_thread_create_and_start(
        &sg_local_ai.response_poll_thread,
        NULL,
        NULL,
        __continuous_response_poll_thread,
        NULL,
        &thread_cfg
    );
    
    if (rt != OPRT_OK) {
        PR_ERR("Failed to create response poll thread: %d", rt);
        sg_local_ai.continuous_mode = 0;
        return rt;
    }
    
    PR_NOTICE("Continuous mode started");
    return OPRT_OK;
}

/**
 * @brief Initialize local AI agent (called on network connect)
 */
static OPERATE_RET __local_ai_agent_init(void *data)
{
    (void)data;
    PR_NOTICE("Local AI agent initializing...");
    
    __start_continuous_mode();
    
    PR_NOTICE("Local AI agent ready - continuous streaming enabled");
    return OPRT_OK;
}

/**
 * @brief Set session ID (not used in simple mode)
 */
void local_ai_agent_set_session(const char *session_id)
{
    (void)session_id;
}

/**
 * @brief Initialize the AI agent module
 */
OPERATE_RET ai_audio_agent_init(AI_AGENT_CBS_T *cbs)
{
    memset(&sg_local_ai, 0, sizeof(LOCAL_AI_AGENT_T));

    if (cbs) {
        memcpy(&sg_local_ai.cbs, cbs, sizeof(AI_AGENT_CBS_T));
    }

    PR_DEBUG("Local AI agent waiting for network...");
    tal_event_subscribe(EVENT_MQTT_CONNECTED, "local_ai_agent", __local_ai_agent_init, SUBSCRIBE_TYPE_ONETIME);

    return OPRT_OK;
}

/**
 * @brief Start audio upload
 */
OPERATE_RET ai_audio_agent_upload_start(uint8_t enable_vad)
{
    (void)enable_vad;
    PR_DEBUG("Audio upload start - streaming mode");
    sg_local_ai.audio_len = 0;
    sg_local_ai.is_uploading = 1;
    return OPRT_OK;
}

/**
 * @brief Upload audio data chunk - streams immediately
 */
OPERATE_RET ai_audio_agent_upload_data(uint8_t *data, uint32_t len)
{
    if (!sg_local_ai.is_uploading || !local_http_is_connected()) {
        return OPRT_COM_ERROR;
    }

    OPERATE_RET rt = __send_audio_chunk_to_server(data, len);
    if (rt == OPRT_OK) {
        sg_local_ai.audio_len += len;
        PR_DEBUG("Audio streamed: %d bytes, total: %d", len, sg_local_ai.audio_len);
    }

    return rt;
}

/**
 * @brief Stop audio upload - but keep mic open for continuous conversation
 */
OPERATE_RET ai_audio_agent_upload_stop(void)
{
    PR_DEBUG("Audio segment complete, total: %d bytes", sg_local_ai.audio_len);
    
    /* Signal end of this audio segment to server */
    if (sg_local_ai.audio_len > 0) {
        __signal_audio_stream_end();
    }
    
    sg_local_ai.audio_len = 0;
    
    /* DON'T stop uploading - keep mic open for continuous conversation */
    /* sg_local_ai.is_uploading = 0; */
    
    /* DON'T call ai_audio_cloud_stop_wait_asr - keep listening */
    
    return OPRT_OK;
}

/**
 * @brief Interrupt chat
 */
OPERATE_RET ai_audio_agent_chat_intrrupt(void)
{
    PR_DEBUG("Chat interrupt");
    sg_local_ai.is_uploading = 0;
    sg_local_ai.audio_len = 0;
    return OPRT_OK;
}

/**
 * @brief Cloud alert (stub)
 */
OPERATE_RET ai_audio_agent_cloud_alert(int type)
{
    PR_DEBUG("Alert: %d (ignored)", type);
    return OPRT_OK;
}

/**
 * @brief Stop text upload (stub)
 */
OPERATE_RET ai_text_agent_upload_stop(void)
{
    return OPRT_OK;
}

/**
 * @brief Upload text (stub)
 */
OPERATE_RET ai_text_agent_upload(uint8_t *data, uint32_t len)
{
    (void)data;
    (void)len;
    return OPRT_OK;
}
