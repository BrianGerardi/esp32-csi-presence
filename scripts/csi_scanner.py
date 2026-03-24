import serial
import time
from collections import Counter
import argparse

def scan_macs(port, baudrate, duration=10):
    print(f"📡 Iniciando escaneo de MACs en {port} a {baudrate} baudios...")
    print(f"Escuchando el canal CSI durante {duration} segundos...\n")
    
    mac_counter = Counter()
    
    try:
        ser = serial.Serial(port, baudrate, timeout=1.0)
    except Exception as e:
        print(f"Error abriendo el puerto: {e}")
        return

    start_time = time.time()
    
    try:
        while time.time() - start_time < duration:
            try:
                raw_line = ser.readline().decode('utf-8', errors='ignore').strip()
                if "CSI_DATA" in raw_line:
                    clean_line = raw_line[raw_line.find("CSI_DATA"):]
                    parts = clean_line.split(',')
                    if len(parts) >= 9:
                        mac = parts[7].upper()
                        mac_counter[mac] += 1
            except Exception:
                pass
                
    except KeyboardInterrupt:
        print("\nEscaneo interrumpido por el usuario.")
    finally:
        ser.close()

    print("\n-----------------------------------------------------")
    print(" 📊 RESULTADOS DEL ESCANEO (TOP DISPOSITIVOS) ")
    print("-----------------------------------------------------")
    
    if not mac_counter:
        print("❌ No se detectó NINGÚN paquete CSI. ¿El ESP32 Receptor está funcionando o el espectro está vacío?")
        return
        
    for mac, count in mac_counter.most_common(10):
        hz = count / duration
        # Si un dispositivo emite a casi 100 Hz, ¡es nuestro Emisor (Tx)!
        is_tx = "⏪ ¡PROBABLE EMISOR TX ESP32!" if hz > 50 else ""
        print(f"MAC: {mac}  |  Paquetes: {count:4d}  |  Velocidad: {hz:5.1f} Hz  {is_tx}")
        
    print("-----------------------------------------------------")
    print("📝 USO: Elige la MAC del Emisor (el de ~100 Hz) y úsala en tu script de presencia.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description='CSI Scanner - Auto descubridor de Emisores')
    parser.add_argument('-p', '--port', required=True, help='Puerto serial (ej. /dev/cu.usbserial-0001)')
    parser.add_argument('-b', '--baudrate', type=int, default=115200, help='Baudios')
    parser.add_argument('-d', '--duration', type=int, default=10, help='Duración del escaneo en segundos')
    args = parser.parse_args()
    
    scan_macs(args.port, args.baudrate, args.duration)
