# Bitácora Técnica de Implementación CSI en ESP32 (ESP-IDF v5.2+)

Este documento recopila el proceso, los errores y las soluciones clave encontradas durante el desarrollo de una herramienta de **Presencia por Radiofrecuencia (CSI)** utilizando dos placas ESP32 y el framework nativo ESP-IDF v5.2+.

---

## 1. El Problema Original: Inyección de Paquetes en v5.2
### Situación
Tratamos de utilizar la clásica técnica de inyección de paquetes crudos por Wi-Fi (usando `esp_wifi_80211_tx`) para inundar el aire con paquetes que el Receptor pudiera escanear y generar métricas CSI.

### Error: El Receptor "no escuchaba" al Emisor
- El Emisor parecía enviar paquetes con éxito a nivel de software.
- Sin embargo, la API del Receptor (`esp_wifi_set_csi_rx_cb`) **ignoraba** sistemáticamente estos paquetes.

### Causa Numérica y Física
El hardware moderno de Espressif extrae el Channel State Information (CSI) **exclusivamente** de tramas transmitidas en la modulación **Orthogonal Frequency-Division Multiplexing (OFDM)** o de formatos *High Throughput (HT)*.
Nuestra función `esp_wifi_80211_tx` estaba emitiendo a la tasa básica (CCK a 1 Mbps), la cual matemáticamente es incapaz de albergar matrices CSI (no contiene el preamble HT-LTF).

---

## 2. Intentos de Corrección Sub-Capa (MAC Headers)
### 2.1 Forzando Modulación a 18Mbps
Introducimos el uso de la API interna `esp_wifi_internal_set_fix_rate` para obligar al Emisor a usar `WIFI_PHY_RATE_18M`. La modulación 18M pertenece estrictamente a OFDM.
Aún así, seguía sin funcionar.

### 2.2 Cambio en la Cabecera de Trama (Frame Control)
Los primeros 2 bytes de nuestra trama inyectada estaban configurados a `0x08 0x00`, lo cual define a una trama de tipo "Data" regular bajo un formato viejo (802.11b/g no-HT). 
Se procedió a alterar la cabecera hexadecimal a `0x88 0x00` para disfrazar el paquete nativamente como **"QoS Data"**, formato intrínsecamente relacionado al protocolo High Throughput.
**Resultado:** La arquitectura de la versión 5.2 de ESP-IDF sigue protegiéndose y tiraba los paquetes al creerlos inválidos durante el checksum.

---

## 3. La Solución Definitiva: Refactor a ESP-NOW
### Solución
Abandonar por completo combatir la inyección de red manual y delegar la formación del paquete base al mismísimo framework. Aprovechamos **ESP-NOW** (el protocolo nativo Point-to-Point de Espressif) creando un `peer` en Broadcast (`FF:FF:FF:FF:FF:FF`).

### Por qué funcionó 
ESP-NOW transmite inherentemente a nivel de MAC utilizando *Action Frames* garantizados de ser válidos y perfectamente acoplados. Bastó una sola línea combinada para el hackeo de la velocidad:
```c
esp_wifi_config_espnow_rate(WIFI_IF_STA, WIFI_PHY_RATE_18M);
```
Con el Emisor vomitando 100 Action Frames por segundo a 18 Mbps, el Receptor promiscuo al fin reaccionó e instantáneamente comenzó a extraer y regurgitar la matriz CSI (observando un flujo constante de ~30 paquetes CSI limpios procesados por segundo en Python).

---

## 4. Filtrado Analítico en Python (`csi_presence.py`)
Con los ESP32 operando exitosamente, el reto se mudó al código encargado de leer y transformar la incomprensible matriz (`I/Q Complex`) a presencia humana.

### 4.1. Prevención del Desbordamiento Serial (ValueError)
**El Error:** Al recibir información cruda como un cañón por el puerto serial a 115200 baudios, a veces los bytes se truncan o desincronizan. Esto causaba un error fatal en Python cuando `np.fromstring` intentaba parsear una cadena deforme (e.g. `"[12, -45, 1x]"`).
**La Solución:** Envolver el parseador dentro de un robusto bloque `try-except ValueError`. Si llega roto, se ignora en silencio (`continue`) sin crashear el motor entero.

### 4.2. El Gigantesco "Ruido de Fase" (Falsos Positivos)
**El Error:** Al testear la métrica de varianza con el cuarto vacío, el Nivel de Actividad (`mean_variance`) se mantenía en picos altísimos >150, diciendo `MOVIMIENTO DETECTADO` constantemente.
**La Causa Física (CFO):** Los datos CSI de un subportador llegan estructurados en pares `(I, Q)` que representan un Número Complejo. Debido a que los relojes de cristal de dos placas WiFi separadas nunca están sintonizados al nanosegundo (*Carrier Frequency Offset*), la fase de la onda recibida da vueltas aleatorias constantemente entre paquete y paquete de un momento a otro. Medir la varianza directamente sobre el vector crudo es captar ese giro rotacional constante como "disturbio".

**La Solución Clave:** Calcular la **Amplitud** (o Magnitud) mediante el Teorema de Pitágoras por sobre la Fase. 
```python
amplitudes = np.sqrt(data_array[0::2]**2 + data_array[1::2]**2)
```
La Amplitud se ve inalterada y ajena al giro veloz de fase de los dos osciladores desincronizados. Con esta pequeña traslación matemática, en escenarios vacíos la línea se vuelve completamente plana (varianza tendiendo a 0), y **solo** se deforma cuando cuerpos físicos caminan en medio del pasillo rompiendo las componentes multipath (Multi-trayectos de propagación).

---

## Estatus Actual
- **Fase 1 completada:** Radar WiFi 100% operativo gracias a la migración a ESP-NOW, captura nativa silenciosa, y compensación de Magnitud del modelo CFO matemático en Python. 
