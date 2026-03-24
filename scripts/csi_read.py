import serial
import csv
import argparse
import time

def main(port, baudrate, output):
    print(f"Abriendo puerto serial {port} a {baudrate} baudios...")
    try:
        ser = serial.Serial(port, baudrate)
    except Exception as e:
        print(f"Error abriendo el puerto: {e}")
        return

    print(f"Guardando datos en {output}")
    with open(output, 'w', newline='') as csvfile:
        csv_writer = csv.writer(csvfile)
        
        # Escribir cabecera
        csv_writer.writerow(['Timestamp', 'RSSI', 'Rate', 'SigMode', 'MCS', 'CWB', 'Smoothing', 'MAC', 'CSI_DATA'])
        
        try:
            while True:
                line = ser.readline().decode('utf-8', errors='ignore').strip()
                if line:
                    print(f"RAW: {line}")
                if line.startswith("CSI_DATA"):
                    parts = line.split(',')
                    if len(parts) >= 9:
                        timestamp = time.time()
                        row = [timestamp] + parts[1:]
                        csv_writer.writerow(row)
                        csvfile.flush()
                        print(f">>> Recibido paquete CSI de {parts[7]} | RSSI: {parts[1]}")
        except KeyboardInterrupt:
            print("\nCaptura finalizada por el usuario.")
            ser.close()

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description='ESP32 CSI Tool Reader')
    parser.add_argument('-p', '--port', required=True, help='Puerto serial (ej. /dev/cu.usbserial-0001)')
    parser.add_argument('-b', '--baudrate', type=int, default=115200, help='Velocidad Serial (Baudios)')
    parser.add_argument('-o', '--output', default='csi_data.csv', help='Archivo de salida CSV')
    args = parser.parse_args()
    
    main(args.port, args.baudrate, args.output)
