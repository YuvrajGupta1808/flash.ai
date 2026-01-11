/**
 * @file tuya_config.h
 * @brief Configuration file for local HTTP-based chat bot
 * 
 * Simple API:
 *   POST /audio    - Send 16kHz PCM audio
 *   GET  /response - Get 16kHz PCM audio response
 */

#ifndef TUYA_CONFIG_H_
#define TUYA_CONFIG_H_

#include "tuya_cloud_types.h"

/**
 * @brief Local HTTP Server Configuration
 */
#ifndef LOCAL_SERVER_HOST
#define LOCAL_SERVER_HOST "10.0.0.51"  /* Your computer's IP on the same WiFi */
#endif

#ifndef LOCAL_SERVER_PORT
#define LOCAL_SERVER_PORT 8000
#endif

/**
 * @brief HTTP Request Timeout (milliseconds)
 */
#ifndef HTTP_REQUEST_TIMEOUT_MS
#define HTTP_REQUEST_TIMEOUT_MS 10000
#endif

/**
 * @brief WiFi Configuration
 */
#ifndef DEFAULT_WIFI_SSID
#define DEFAULT_WIFI_SSID "AngreziMedium"
#endif

#ifndef DEFAULT_WIFI_PSWD
#define DEFAULT_WIFI_PSWD "Angrezi1308"
#endif

#endif
