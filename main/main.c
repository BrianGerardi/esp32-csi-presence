#include "esp_event.h"
#include "esp_log.h"
#include "esp_mac.h"
#include "esp_system.h"
#include "esp_wifi.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "nvs_flash.h"
#include <stdio.h>
#include <string.h>
#include "esp_private/wifi.h"
#include "esp_now.h"

static const char *TAG = "CSI_TOOL";

// ---------------------------------------------------------
// CONFIGURACION: Descomentar la siguiente linea para compilar
// como el dispositivo EMISOR (Tx). Si esta comentada, operara
// como RECEPTOR (Rx).
// ---------------------------------------------------------
// #define IS_SENDER 1

// Canal Wi-Fi a utilizar para la inyeccion y captura (alejado del Canal 1)
#define CONFIG_CSI_CHANNEL 11

#ifndef IS_SENDER
static void csi_rx_cb(void *ctx, wifi_csi_info_t *data) {
  if (!data || !data->buf || data->len == 0)
    return;

  wifi_pkt_rx_ctrl_t *rx_ctrl = &data->rx_ctrl;

  // Filtramos solo si es necesario, por ahora mandamos todo al serial
  // Formato CSV para facil parseo por Python:
  // CSI_DATA,rssi,rate,sig_mode,mcs,cwb,smoothing,mac_origen,[payload_csi...]

  printf("CSI_DATA,%d,%d,%d,%d,%d,%d,", rx_ctrl->rssi, rx_ctrl->rate,
         rx_ctrl->sig_mode, rx_ctrl->mcs, rx_ctrl->cwb, rx_ctrl->smoothing);

  printf("%02X:%02X:%02X:%02X:%02X:%02X,[", data->mac[0], data->mac[1],
         data->mac[2], data->mac[3], data->mac[4], data->mac[5]);

  for (int i = 0; i < data->len; i++) {
    printf("%d%s", data->buf[i], (i == data->len - 1) ? "" : " ");
  }
  printf("]\n");
}
#endif

void app_main(void) {
  esp_err_t ret = nvs_flash_init();
  if (ret == ESP_ERR_NVS_NO_FREE_PAGES ||
      ret == ESP_ERR_NVS_NEW_VERSION_FOUND) {
    ESP_ERROR_CHECK(nvs_flash_erase());
    ret = nvs_flash_init();
  }
  ESP_ERROR_CHECK(ret);
  
  // Aumentar velocidad serial para soportar 100Hz de datos CSI
  // 921600 es una velocidad estándar compatible con la mayoría de adaptadores
  esp_log_level_set("*", ESP_LOG_INFO);
  
  ESP_ERROR_CHECK(esp_netif_init());
  ESP_ERROR_CHECK(esp_event_loop_create_default());

  wifi_init_config_t cfg = WIFI_INIT_CONFIG_DEFAULT();
  ESP_ERROR_CHECK(esp_wifi_init(&cfg));

  ESP_ERROR_CHECK(esp_wifi_set_mode(WIFI_MODE_STA));
  ESP_ERROR_CHECK(esp_wifi_start());
  
  wifi_promiscuous_filter_t filter = {.filter_mask = WIFI_PROMIS_FILTER_MASK_ALL};
  ESP_ERROR_CHECK(esp_wifi_set_promiscuous_filter(&filter));
  ESP_ERROR_CHECK(esp_wifi_set_promiscuous(true));
  
  ESP_ERROR_CHECK(
      esp_wifi_set_channel(CONFIG_CSI_CHANNEL, WIFI_SECOND_CHAN_NONE));

#ifdef IS_SENDER
  ESP_ERROR_CHECK(esp_now_init());
  
  esp_now_peer_info_t peerInfo = {};
  memset(&peerInfo, 0, sizeof(peerInfo));
  memset(peerInfo.peer_addr, 0xFF, 6); // Broadcast a todo el entorno
  peerInfo.channel = CONFIG_CSI_CHANNEL;
  peerInfo.ifidx = WIFI_IF_STA;
  peerInfo.encrypt = false;
  ESP_ERROR_CHECK(esp_now_add_peer(&peerInfo));

  // Forzamos modulación OFDM (18 Mbps) en ESP-NOW para garantizar extraccion de matriz CSI
  ESP_ERROR_CHECK(esp_wifi_config_espnow_rate(WIFI_IF_STA, WIFI_PHY_RATE_18M));
  
  ESP_LOGI(TAG, "Iniciando EMISOR (Tx) via ESP-NOW a 18Mbps (OFDM)");

  uint8_t payload[] = "CSI_BEACON_ESP32";

  int count = 0;
  while (1) {
    esp_err_t err = esp_now_send(peerInfo.peer_addr, payload, sizeof(payload));
    if (err != ESP_OK) {
        ESP_LOGE(TAG, "Error inyectando paquete ESP-NOW: %s", esp_err_to_name(err));
    }
    if (++count % 100 == 0) {
        ESP_LOGI(TAG, "Enviados 100 paquetes ESP-NOW...");
    }
    vTaskDelay(pdMS_TO_TICKS(10)); // 10ms = 100Hz
  }
#else
  ESP_LOGI(TAG, "Iniciando como RECEPTOR (Rx) de datos CSI");

  wifi_csi_config_t csi_config = {.lltf_en = true,
                                  .htltf_en = true,
                                  .stbc_htltf2_en = true,
                                  .ltf_merge_en = true,
                                  .channel_filter_en = true,
                                  .manu_scale = false,
                                  .shift = false};
  ESP_ERROR_CHECK(esp_wifi_set_csi_config(&csi_config));
  ESP_ERROR_CHECK(esp_wifi_set_csi_rx_cb(&csi_rx_cb, NULL));
  ESP_ERROR_CHECK(esp_wifi_set_csi(true));

  while (1) {
    ESP_LOGD(TAG, "Esperando datos CSI...");
    vTaskDelay(pdMS_TO_TICKS(5000));
  }
#endif
}
