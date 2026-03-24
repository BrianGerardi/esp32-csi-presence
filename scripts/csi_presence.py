import serial
import numpy as np
import argparse
from collections import deque
import time

def main(port, baudrate, target_mac):
    print(f"Iniciando Detector de Presencia en {port}...")
    if target_mac:
        print(f"Filtrando por MAC: {target_mac}")
    else:
        print("ADVERTENCIA: No se definió filtro MAC. Escuchando todos los paquetes.")
        print("Te recomiendo usar -m MAC_EMISOR para evitar ruido de otros routers.")

    try:
        ser = serial.Serial(port, baudrate)
    except Exception as e:
        print(f"Error abriendo el puerto: {e}")
        return

    # Ventana deslizante para guardar las matrices CSI recientes
    WINDOW_SIZE = 40  # Cantidad de paquetes a almacenar antes de calcular la varianza
    csi_window = deque(maxlen=WINDOW_SIZE)
    
    # Umbral de detección empírico (deberás ajustarlo según tu habitación/antenas)
    THRESHOLD = 10.0  

    count = 0
    start_time = time.time()
    
    # Para suavizar el nivel de alerta
    alert_level = 0.0

    print("\n-------------------------------------------")
    print(" 📡 Analizando el entorno. Espere a llenar la ventana...")
    print("-------------------------------------------\n")

    try:
        while True:
            raw_line = ser.readline().decode('utf-8', errors='ignore').strip()
            
            if "CSI_DATA" in raw_line:
                # Extraer la parte que comience con CSI_DATA para evitar errores de concatenación
                clean_line = raw_line[raw_line.find("CSI_DATA"):]
                parts = clean_line.split(',')
                if len(parts) < 9: continue
                
                mac = parts[7]
                
                # Descartamos información de otras direcciones MAC si se proporcionó un filtro
                if target_mac and target_mac.upper() != mac.upper():
                    print(f"\r[DEBUG] Filtrada MAC vecina: {mac} (esperando {target_mac})      ", end="")
                    continue
                
                data_str = parts[8].strip('[]')
                try:
                    data_array = np.fromstring(data_str, sep=' ')
                    # Los datos CSI vienen en pares [Imaginario, Real] (I, Q)
                    if len(data_array) == 0 or len(data_array) % 2 != 0:
                        continue
                        
                    # Calculamos Magnitud (Amplitud) para eliminar el monstruoso ruido de fase
                    amplitudes = np.sqrt(data_array[0::2]**2 + data_array[1::2]**2)
                except ValueError:
                    continue
                
                if len(amplitudes) > 0:
                    # Garantizar que todos los arrays en la ventana midan lo mismo para evitar crashes
                    if len(csi_window) > 0 and len(amplitudes) != len(csi_window[-1]):
                        continue
                        
                    csi_window.append(amplitudes)
                    
                    # Una vez que tenemos la ventana llena, evaluamos la presencia
                    if len(csi_window) == WINDOW_SIZE:
                        # Convertir deque a numpy array (filas: tiempo, cols: subportadoras)
                        window_matrix = np.array(csi_window)
                        
                        count += 1
                        
                        # 1. Calculamos la varianza temporal para CADA subportadora (eje 0 = tiempo)
                        #    Si la habitación está vacía, el valor de una subportadora apenas cambia -> varianza baja
                        #    Si alguien se mueve, rebota la señal y la varianza se dispara
                        variances = np.var(window_matrix, axis=0)
                        
                        # 2. Promediamos las varianzas de todas las subportadoras para obtener una única "métrica de perturbación"
                        mean_variance = np.mean(variances)
                        
                        # Filtro suavizador simple (Low Pass Filter) para alert_level
                        alert_level = (alert_level * 0.7) + (mean_variance * 0.3)
                        
                        # Imprimir estado sin saltos de linea locos (\r vuelve al inicio de la linea)
                        now = time.time()
                        fps = count / (now - start_time)
                        
                        if alert_level > THRESHOLD:
                            status = "🔴 MOVIMIENTO DETECTADO"
                        else:
                            status = "🟢 DESPEJADO            "
                            
                        print(f"\r[{fps:.1f} Pkt/s] Nivel Actividad: {alert_level:6.1f} | Estado: {status}", end="")
                        
                        # Reiniciamos contador de FPS cada 5 segundos para que sea exacto
                        if count > 500: 
                            count = 0
                            start_time = time.time()

    except KeyboardInterrupt:
        print("\n\nCerrando detector de presencia...")
        ser.close()

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description='ESP32 CSI Presence Detector')
    parser.add_argument('-p', '--port', required=True, help='Puerto serial (ej. /dev/cu.usbserial-0001)')
    parser.add_argument('-b', '--baudrate', type=int, default=115200, help='Baudios')
    parser.add_argument('-m', '--mac', default=None, help='Filtrar por MAC (ej. CE:33:91:6A:0A:60)')
    args = parser.parse_args()
    
    main(args.port, args.baudrate, args.mac)
