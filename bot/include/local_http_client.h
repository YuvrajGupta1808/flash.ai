/**
 * @file local_http_client.h
 * @brief Simple HTTP client interface - /audio and /response endpoints only
 */

#ifndef LOCAL_HTTP_CLIENT_H_
#define LOCAL_HTTP_CLIENT_H_

#include "tuya_cloud_types.h"

#ifdef __cplusplus
extern "C" {
#endif

/**
 * @brief Check if network is connected
 * @return 1 if connected, 0 otherwise
 */
uint8_t local_http_is_connected(void);

#ifdef __cplusplus
}
#endif

#endif /* LOCAL_HTTP_CLIENT_H_ */
