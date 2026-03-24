import serial
import matplotlib.pyplot as plt
import numpy as np
import argparse
import re

def main(port, baudrate, target_mac):
    print(f"Iniciando visualizador en puerto {port}...")
    print(f"Filtrando por MAC: {target_mac}")
    
    try:
        ser = serial.Serial(port, baudrate)
    except Exception as e:
        print(f"Error abriendo el puerto: {e}")
        return

    # Configuración de Matplotlib para tiempo real
    plt.ion()
    fig, ax = plt.subplots(figsize=(10, 6))
    
    # El ESP32 suele devolver 64 subportadoras (para 20MHz)
    # Algunas son nulas, pero el array suele tener ~64 valores.
    x = np.arange(64) 
    line, = ax.plot(x, np.zeros(64), color='cyan', lw=2)
    
    ax.set_ylim(-130, 10) # Rango típico de los valores CSI crudos
    ax.set_title(f"CSI en Tiempo Real - Filtrando: {target_mac}")
    ax.set_xlabel("Subportadora")
    ax.set_ylabel("Fase / Amplitud (Cruda)")
    ax.grid(True, alpha=0.3)
    
    plt.show()

    count = 0
    try:
        while True:
            raw_line = ser.readline().decode('utf-8', errors='ignore').strip()
            
            if "CSI_DATA" in raw_line:
                clean_line = raw_line[raw_line.find("CSI_DATA"):]
                parts = clean_line.split(',')
                if len(parts) < 9: continue
                
                mac = parts[7]
                
                # Filtrar por MAC si se solicita
                if target_mac and target_mac.upper() != mac.upper():
                    continue
                
                # Extraer el array de datos [...]
                data_str = parts[8].strip('[]')
                data_array = np.fromstring(data_str, sep=' ')
                
                if len(data_array) > 0:
                    # Ajustar dimensiones si es necesario
                    if len(data_array) != len(x):
                        x = np.arange(len(data_array))
                        line.set_xdata(x)
                        ax.set_xlim(0, len(data_array))
                    
                    line.set_ydata(data_array)
                    
                    # Actualizar gráfico de forma segura en Mac
                    if count % 3 == 0:
                        plt.pause(0.001)
                    
                    count += 1
                    if count % 50 == 0:
                        print(f"Graficados {count} paquetes de {mac}")
            else:
                if len(raw_line) > 5:
                    print(f"Ignorando trama extraña: {raw_line[:60]}...")

    except KeyboardInterrupt:
        print("\nCerrando visualizador...")
        ser.close()
        plt.close()

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description='ESP32 CSI Real-time Visualizer')
    parser.add_argument('-p', '--port', required=True, help='Puerto serial (ej. /dev/cu.usbserial-0001)')
    parser.add_argument('-b', '--baudrate', type=int, default=115200, help='Baudios')
    parser.add_argument('-m', '--mac', default=None, help='Filtrar por MAC (ej. a4:f0:0f:67:fb:68)')
    args = parser.parse_args()
    
    main(args.port, args.baudrate, args.mac)
