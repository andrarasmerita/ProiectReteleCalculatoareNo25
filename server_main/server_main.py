# server_main/server_main.py
import socket
import json
import threading
import time
from pathlib import Path

# ===== CONFIGURARE =====
SERVER_HOST = '0.0.0.0'
SERVER_PORT = 5053
HOSTS_FILE = 'hosts_main.txt'
MAX_HOPS = 5  # Previne cicluri infinit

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
    print(f"[SERVER MAIN] Salvat: {hostname} -> {ip}")

def valideaza_hostname(hostname):
    """Validează format hostname (ex: google.com)"""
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

def extrage_domeniu(hostname):
    """Extrage domeniul din hostname (ex: google.com din www.google.com)"""
    parts = hostname.split('.')
    if len(parts) >= 2:
        return '.'.join(parts[-2:])
    return hostname

# ===== LOGICĂ SERVER =====

def rezolva_local(hostname, hosts):
    """Caută hostname în baza locală"""
    return hosts.get(hostname)

def contacteaza_server_secondary(hostname):
    """Contactează SERVER SECUNDAR pentru domenii pe care nu le gestionează"""
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(3)
        sock.connect(('dns_server_secondary', 5054))  # CORECT: Nume container Docker
        
        # Pregătește query
        query = {
            "type": "query",
            "hostname": hostname,
            "hops": 1
        }
        
        # Trimite query
        sock.sendall(json.dumps(query).encode() + b'\n')
        
        # Așteaptă răspuns
        response_data = sock.recv(1024).decode()
        sock.close()
        
        response = json.loads(response_data)
        print(f"[SERVER MAIN] Răspuns de la SERVER SECONDARY: {response}")
        return response
        
    except Exception as e:
        print(f"[SERVER MAIN] Eroare la contactarea SERVER SECONDARY: {e}")
        return None

def proceseaza_cerere(hostname, hops=0):
    """Procesează o cerere de rezolvare"""
    
    # Validare
    if not valideaza_hostname(hostname):
        return {"type": "response", "status": "invalid_hostname"}
    
    # Verifică dacă am depășit limita de hop-uri
    if hops >= MAX_HOPS:
        print(f"[SERVER MAIN] Max hops atins pentru {hostname}")
        return {"type": "response", "hostname": hostname, "status": "not_found"}
    
    # 1. Caută local
    hosts = citeste_hosts()
    ip_local = rezolva_local(hostname, hosts)
    
    if ip_local:
        print(f"[SERVER MAIN] Găsit local: {hostname} -> {ip_local}")
        return {"type": "response", "hostname": hostname, "ip": ip_local, "status": "found"}
    
    # 2. Dacă nu e local, încearcă SERVER SECONDARY
    print(f"[SERVER MAIN] Nu găsit local. Contactez SERVER SECONDARY...")
    response = contacteaza_server_secondary(hostname)
    
    if response and response.get("status") == "found":
        # Salvează rezultatul pozitiv local
        salveaza_host(hostname, response["ip"])
        return response
    
    # 3. Dacă nici SERVER SECONDARY nu știe, răspunde negativ
    print(f"[SERVER MAIN] {hostname} nu a fost găsit nicăieri")
    return {"type": "response", "hostname": hostname, "status": "not_found"}

def gestioneaza_client(connection, client_address):
    """Gestionează o conexiune client într-un thread separat"""
    try:
        print(f"[SERVER MAIN] Conexiune acceptată de la {client_address}")
        
        # Primește query
        data = connection.recv(1024).decode()
        if not data:
            return
        
        query = json.loads(data)
        print(f"[SERVER MAIN] Query primit: {query}")
        
        # Procesează
        hostname = query.get("hostname")
        hops = query.get("hops", 0)
        response = proceseaza_cerere(hostname, hops)
        
        # Trimite răspuns
        connection.sendall(json.dumps(response).encode())
        print(f"[SERVER MAIN] Răspuns trimis: {response}")
        
    except json.JSONDecodeError:
        connection.sendall(json.dumps({"error": "Invalid JSON"}).encode())
    except Exception as e:
        print(f"[SERVER MAIN] Eroare: {e}")
    finally:
        connection.close()

# ===== PORNIRE SERVER =====

def porneste_server():
    """Pornește server-ul și așteaptă conexiuni"""
    server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server_socket.bind((SERVER_HOST, SERVER_PORT))
    server_socket.listen(5)
    
    print(f"[SERVER MAIN] Serverul este pornit pe {SERVER_HOST}:{SERVER_PORT}")
    print(f"[SERVER MAIN] Așteaptă conexiuni...")
    
    try:
        while True:
            connection, client_address = server_socket.accept()
            # Creează thread pentru fiecare client
            thread = threading.Thread(target=gestioneaza_client, args=(connection, client_address))
            thread.daemon = True
            thread.start()
    except KeyboardInterrupt:
        print("[SERVER MAIN] Serverul se oprește...")
    finally:
        server_socket.close()

if __name__ == "__main__":
    porneste_server()