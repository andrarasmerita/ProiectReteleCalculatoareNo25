# client/client.py
import socket
import json
from pathlib import Path

# ===== CONFIGURARE =====
SERVER_HOST = 'localhost'
SERVER_PORT = 5053
CACHE_FILE = 'cache_client.txt'

# ===== FUNCȚII DE UTILITATE =====

def citeste_cache():
    """Citește cache-ul local al clientului"""
    cache = {}
    try:
        with open(CACHE_FILE, 'r') as f:
            for linie in f:
                linie = linie.strip()
                if linie and '=' in linie:
                    hostname, ip = linie.split('=', 1)
                    cache[hostname.strip()] = ip.strip()
    except FileNotFoundError:
        Path(CACHE_FILE).touch()
    return cache

def salveaza_in_cache(hostname, ip):
    """Salvează rezultat în cache local"""
    with open(CACHE_FILE, 'a') as f:
        f.write(f"{hostname}={ip}\n")
    print(f"[CLIENT] Salvat în cache: {hostname} -> {ip}")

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

# ===== LOGICĂ CLIENT =====

def rezolva_hostname(hostname):
    """Rezolvă un hostname: verifica cache local, apoi contactează server"""
    
    print(f"\n[CLIENT] Rezolv: {hostname}")
    
    # Validare
    if not valideaza_hostname(hostname):
        print(f"[CLIENT] Hostname invalid: {hostname}")
        return None
    
    # 1. Verifică cache local
    cache = citeste_cache()
    if hostname in cache:
        result = cache[hostname]
        if result == "NOT_FOUND":
            print(f"[CLIENT] Cache: {hostname} NU EXISTĂ (negativ)")
            return None
        else:
            print(f"[CLIENT] Cache: {hostname} -> {result}")
            return result
    
    print(f"[CLIENT] Nu e în cache. Contactez serverul...")
    
    # 2. Contactează SERVER PRINCIPAL
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(5)
        sock.connect((SERVER_HOST, SERVER_PORT))
        
        # Pregătește query
        query = {
            "type": "query",
            "hostname": hostname,
            "hops": 0
        }
        
        # Trimite
        sock.sendall(json.dumps(query).encode())
        print(f"[CLIENT] Query trimis: {query}")
        
        # Primește răspuns
        response_data = sock.recv(1024).decode()
        sock.close()
        
        response = json.loads(response_data)
        print(f"[CLIENT] Răspuns primit: {response}")
        
        # 3. Salvează în cache
        if response.get("status") == "found":
            ip = response.get("ip")
            salveaza_in_cache(hostname, ip)
            return ip
        else:
            # Cache negativ
            salveaza_in_cache(hostname, "NOT_FOUND")
            print(f"[CLIENT] {hostname} NU a fost găsit nicăieri")
            return None
        
    except socket.timeout:
        print(f"[CLIENT] Timeout: Serverul nu a răspuns în timp")
        return None
    except ConnectionRefusedError:
        print(f"[CLIENT] Eroare: Serverul nu e disponibil")
        return None
    except Exception as e:
        print(f"[CLIENT] Eroare: {e}")
        return None

# ===== INTERFAȚĂ CLIENT =====

def meniu_interactiv():
    """Meniu interactiv pentru client"""
    print("\n" + "="*50)
    print("CLIENT DNS SIMPLIFICAT")
    print("="*50)
    
    while True:
        hostname = input("\nIntroduceți hostname (sau 'exit' pentru a ieși): ").strip()
        
        if hostname.lower() == 'exit':
            print("[CLIENT] Deconectare...")
            break
        
        if hostname:
            ip = rezolva_hostname(hostname)
            if ip:
                print(f"✓ {hostname} -> {ip}")
            else:
                print(f"✗ {hostname} nu a putut fi rezolvat")

if __name__ == "__main__":
    meniu_interactiv()