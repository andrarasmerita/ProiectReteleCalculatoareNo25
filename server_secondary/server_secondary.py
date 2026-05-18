# server_secondary/server_secondary.py
import socket
import json
import threading
from pathlib import Path

# ===== CONFIGURARE =====
SERVER_HOST = '0.0.0.0'
SERVER_PORT = 5054
HOSTS_FILE = 'hosts_secondary.txt'
MAX_HOPS = 5

# ===== FUNCȚII DE UTILITATE =====

def citeste_hosts():
    """Citește baza de date a serverului din fisier"""
    hosts = {}
    try:
        with open(HOSTS_FILE, 'r') as f:
            for linie in f:
                linie = linie.strip()
                if linie and '=' in linie:
                    hostname, ip = linie.split('=', 1)
                    hosts[hostname.strip()] = ip.strip()
    except FileNotFoundError:
        print(f"Fișier {HOSTS_FILE} nu găsit. Se creează...")
        Path(HOSTS_FILE).touch()
    return hosts

def salveaza_host(hostname, ip):
    """Salvează o nouă asociere hostname -> IP în fisier"""
    with open(HOSTS_FILE, 'a') as f:
        f.write(f"{hostname}={ip}\n")
    print(f"[SERVER SECONDARY] Salvat: {hostname} -> {ip}")

def valideaza_hostname(hostname):
    """Validează format hostname"""
    if not hostname or len(hostname) > 253:
        return False
    parts = hostname.split('.')
    if len(parts) < 2:
        return False
    for part in parts:
        if not part or len(part) > 63:
            return False
        if not all(c.isalnum() or c == '-' for c in part):
            return False
    return True

# ===== LOGICĂ SERVER =====

def rezolva_local(hostname, hosts):
    """Caută hostname în baza locală"""
    return hosts.get(hostname)

def proceseaza_cerere(hostname, hops=0):
    """Procesează o cerere de rezolvare"""
    
    if not valideaza_hostname(hostname):
        return {"type": "response", "status": "invalid_hostname"}
    
    if hops >= MAX_HOPS:
        print(f"[SERVER SECONDARY] Max hops atins pentru {hostname}")
        return {"type": "response", "hostname": hostname, "status": "not_found"}
    
    hosts = citeste_hosts()
    ip_local = rezolva_local(hostname, hosts)
    
    if ip_local:
        print(f"[SERVER SECONDARY] Găsit local: {hostname} -> {ip_local}")
        return {"type": "response", "hostname": hostname, "ip": ip_local, "status": "found"}
    
    print(f"[SERVER SECONDARY] {hostname} nu a fost găsit")
    return {"type": "response", "hostname": hostname, "status": "not_found"}

def gestioneaza_client(connection, client_address):
    """Gestionează o conexiune client"""
    try:
        print(f"[SERVER SECONDARY] Conexiune acceptată de la {client_address}")
        
        data = connection.recv(1024).decode()
        if not data:
            return
        
        query = json.loads(data)
        print(f"[SERVER SECONDARY] Query primit: {query}")
        
        hostname = query.get("hostname")
        hops = query.get("hops", 0)
        response = proceseaza_cerere(hostname, hops)
        
        connection.sendall(json.dumps(response).encode())
        print(f"[SERVER SECONDARY] Răspuns trimis: {response}")
        
    except json.JSONDecodeError:
        connection.sendall(json.dumps({"error": "Invalid JSON"}).encode())
    except Exception as e:
        print(f"[SERVER SECONDARY] Eroare: {e}")
    finally:
        connection.close()

# ===== PORNIRE SERVER =====

def porneste_server():
    """Pornește server-ul"""
    server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server_socket.bind((SERVER_HOST, SERVER_PORT))
    server_socket.listen(5)
    
    print(f"[SERVER SECONDARY] Serverul este pornit pe {SERVER_HOST}:{SERVER_PORT}")
    print(f"[SERVER SECONDARY] Așteaptă conexiuni...")
    
    try:
        while True:
            connection, client_address = server_socket.accept()
            thread = threading.Thread(target=gestioneaza_client, args=(connection, client_address))
            thread.daemon = True
            thread.start()
    except KeyboardInterrupt:
        print("[SERVER SECONDARY] Serverul se oprește...")
    finally:
        server_socket.close()

if __name__ == "__main__":
    porneste_server()