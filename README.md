# ESP32 CSI Data Collector (ESP-IDF v5.2+)

Este proyecto permite extraer la información de estado de canal (CSI) en las placas ESP32 para aplicaciones de detección de presencia, movimiento y gestos en interiores (WiFi sensing).

Está reescrito desde cero utilizando la versión moderna de **ESP-IDF** (`esp_wifi_set_csi_rx_cb`), por lo que puedes aprovechar las últimas optimizaciones y herramientas de Espressif.

## Arquitectura (Emisor y Receptor)

Dado que cuentas con varios ESP32 (NodeMCU), este repositorio unificado te permite configurar cada placa de forma independiente cambiando tan solo una línea de código.

*   **Emisor (Tx):** Inyecta continuamente ráfagas 802.11 al aire en el Canal 1. Al no estar conectado a un router específico, lanza los paquetes directamente a la frecuencia base.
*   **Receptor (Rx):** Escucha en modo *Promiscuo* todo el tráfico en el Canal 1, computa las matrices CSI de las señales de radio recibidas y envía estos números puros al puerto serie.

### Cómo cambiar el rol de la placa

1. Abre el archivo `main/main.c`.
2. Busca la línea `// #define IS_SENDER 1`.
3. **Para placa Receptor (Rx):** Déjala comentada.
4. **Para placa Emisor (Tx):** Descoméntala para que quede `#define IS_SENDER 1`.

## Compilación y Flasheo

Si instalaste el ESP-IDF desde la terminal, actívalo y compila:

```bash
get_idf
cd ProyectoRFConESP
idf.py set-target esp32
idf.py build
idf.py -p PUERTO_USB flash monitor
```

## Recolectando los Datos en la PC

Para guardar todo el historial de fluctuaciones de la señal que llegan al Receptor (Rx) y limpiarlas/procesarlas luego, ejecuta el script de Python provisto.

Primero, instala si te falta la librería `pyserial`:
```bash
pip install pyserial
```

Luego, mientras el **Receptor** está conectado por USB (por ejemplo en el puerto `/dev/cu.usbserial-0001` - el cual debes consultar según tu mac), corre:

```bash
python scripts/csi_read.py -p /dev/cu.usbserial-0001 -o data/captura1_vacio.csv
```

A partir de ahí, prende tus placas Emisoras, conéctalas a un powerbank o a la pared, camina por la habitación, ¡y verás cómo el archivo CSV se llena de miles de datos subportadora por subportadora de las ondas!
