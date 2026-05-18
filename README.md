# Sistem Distribuit de Rezolvare DNS - Proiect Rețele de Calculatoare

## Cuprins
1. Descriere Generală
2. Arhitectura Sistemului
3. Protocol de Comunicare
4. Componente Principale
5. Instalare și Rulare
6. Scenarii de Test
7. Tratarea Cazurilor Speciale
8. Mecanisme de Robustețe

---

## Descriere Generală

Acest proiect implementează un sistem distribuit de rezolvare a numelor de gazdă în adrese IP, similar cu funcționalitatea unui sistem DNS simplificat. Scopul principal este de a demonstra principiile arhitecturii distribuită prin implementarea unui serviciu de translație hostname - IP pe mai multe noduri cooperante.

Sistemul constă din trei componente principale: un server principal responsabil pentru domenii principale, un server secundar pentru domenii secundare, și un client care efectuează interogări și menține cache local. Comunicarea între componente se realizează prin socket-uri TCP, iar persistența datelor se asigură prin fișiere text în format simplu.

Obiectivele proiectului sunt următoarele: implementarea unui server concurent capabil să gestioneze mai mulți clienți simultan, realizarea unui sistem de caching pe mai niveluri, implementarea forwarding-ului corect între servere, tratarea cazurilor de eroare și a timeout-urilor, limitarea recursivității pentru evitarea ciclurilor infinite, și asigurarea persistenței datelor prin fișiere text.

---

## Arhitectura Sistemului

Sistemul este organizat în trei straturi principale care comunică între ele printr-un protocol text bazat pe JSON. Fiecare strat are responsabilități clare și bine definite.

Nivelul client cuprinde o aplicație locală care primește interogări de la utilizator. Clientul menține un fișier cache local în care stochează rezultatele anterioare. Atunci când un utilizator solicită rezolvarea unui hostname, clientul verifica mai întâi în cache-ul local. Dacă intrarea se găsește în cache, răspunsul este dat imediat fără contactarea vreunui server. Dacă intrarea nu se găsește, clientul contactează serverul principal și salvează rezultatul în cache pentru utilizări viitoare.

Nivelul server principal ascultă pe portul 5053 și este responsabil pentru gestionarea unui set de domenii principale. Serverul primește cereri de la clienți și alte servere, iar pentru fiecare cerere creează un thread dedicat. Atunci când o cerere sosește, serverul verifica mai întâi în baza de date locală. Dacă domeniul este găsit, răspunsul este trimis imediat clientului. Dacă domeniul nu este găsit local, serverul verifica dacă are configurat un server secundar responsabil pentru domeniul respectiv. Dacă da, contactează acel server și obține răspunsul, pe care îl salvează în baza locală pentru referințe viitoare și îl transmite clientului.

Nivelul server secundar ascultă pe portul 5054 și gestionează domenii diferite de cele ale serverului principal. Serverul secundar funcționează similar cu serverul principal, dar nu contactează alte servere. Este un nod terminal care răspunde cu informațiile pe care le cunoaște sau cu un răspuns negativ dacă domeniul nu se găsește.

---

## Protocol de Comunicare

Sistemul utilizează un protocol de comunicare bazat pe JSON text transmis prin socket-uri TCP. Fiecare mesaj este o linie JSON care este trimisă și primită complet. Protocolul definește trei tipuri principale de mesaje: cereri de rezolvare, răspunsuri pozitive și răspunsuri negative.

O cerere de rezolvare conține câmpurile: tip de mesaj (query), hostname-ul care trebuie rezolvat, și numărul de salt-uri din rețea. Inițial, clientul trimite o cerere cu hops setat la 0. Atunci când serverul principal contactează serverul secundar, incrementează valoarea hops la 1.

O răspuns pozitiv conține tip de mesaj (response), hostname-ul, adresa IP găsită și status-ul "found". Un răspuns negativ conține tip de mesaj (response), hostname-ul, și status-ul "not_found" fără a include vreo adresă IP.

Formatul exact al mesajelor este următorul. O cerere are structura: {"type": "query", "hostname": "example.com", "hops": 0}. Un răspuns pozitiv are structura: {"type": "response", "hostname": "example.com", "ip": "93.184.216.34", "status": "found"}. Un răspuns negativ are structura: {"type": "response", "hostname": "example.com", "status": "not_found"}.

Avantajul utilizării JSON este că formatul este uman-citibil, ușor de parsat și extins. Protocolul este simplu dar suficient de expresiv pentru nevoile acestui sistem.

---

## Componente Principale

### Client

Clientul este aplicația locală care interacționează cu utilizatorul și gestionează cache-ul local. Responsabilități principale sunt primirea interogărilor de la utilizator, validarea formatului hostname-ului, verificarea cache-ului local, contactarea serverului principal atunci când este necesar, și salvarea rezultatelor în cache.

Fluxul de executare al clientului funcționează după cum urmează. Utilizatorul introduce un hostname care trebuie rezolvat. Clientul validează mai întâi dacă hostname-ul are un format valid, respectând standardele DNS. După validare, se verifica fișierul cache local. Dacă o intrare este găsită în cache, se verifica dacă este o intrare pozitivă (cu o adresă IP) sau negativă (marcată ca NOT_FOUND). În ambele cazuri, rezultatul este returnat utilizatorului fără contact suplimentar cu serverul. Dacă intrarea nu se găsește în cache, clientul se conectează la serverul principal, trimite o cerere JSON, și așteaptă răspunsul. După primirea răspunsului, indiferent dacă este pozitiv sau negativ, rezultatul se salvează în cache-ul local și se afișează utilizatorului.

Fișierul cache local este o simplă colecție de linii text, fiecare linie conținând o intrare. Intrările pozitive au formatul hostname=adresa_ip, de exemplu google.com=8.8.8.8. Intrările negative au formatul hostname=NOT_FOUND, de exemplu unknown.com=NOT_FOUND. Formatul simplu permite citire și scriere rapide fără necesitatea unui parser complex.

### Server Principal

Serverul principal ascultă pe portul 5053 și gestionează un set de domenii pentru care este responsabil. Responsabilități principale sunt acceptarea conexiunilor de la clienți, validarea cererilor, rezolvarea locală a hostname-urilor, forwarding-ul cererilor la serverul secundar când este necesar, și răspunderea la clienți cu rezultatele obținute.

Fluxul de executare al serverului principal funcționează după cum urmează. Serverul creează un socket TCP și îl leagă la portul 5053. Apoi intră într-o buclă infinită unde ascultă conexiuni noi. Atunci când o conexiune sosește, se creează un thread dedicat pentru a gestiona cererea, iar bucla continuă să asculte alte conexiuni. În thread-ul dedicat, se primește cererea JSON de la client, se validează hostname-ul, se verifica dacă sunt depășite limitele de recursivitate, și se verifica baza de date locală. Dacă domeniul este găsit local, se trimite imediat răspunsul. Dacă nu este găsit, se contactează serverul secundar cu un timeout de 3 secunde. Dacă serverul secundar răspunde pozitiv, rezultatul se salvează local și se transmite clientului. Dacă răspunsul este negativ sau dacă serverul secundar nu răspunde, se trimite un răspuns negativ clientului.

Baza de date locală a serverului principal este un fișier text care conține intrări în format hostname=adresa_ip. Fișierul este citit din memorie la fiecare cerere pentru a se asigura că sunt folosite datele actualizate. Atunci când un rezultat pozitiv este primit de la serverul secundar, o nouă linie este adăugată la fișierul local pentru caching-ul serverului.

Concurența este realizată prin utilizarea thread-urilor Python. Fiecare conexiune de client este servită într-un thread separat, ceea ce permite serverului să proceseze mai mulți clienți în paralel. Această abordare asigură că un client lent nu va bloca alte clienți din a fi serviți.

### Server Secundar

Serverul secundar ascultă pe portul 5054 și gestionează un set diferit de domenii. Responsabilități principale sunt acceptarea conexiunilor de la serverul principal, validarea cererilor, rezolvarea locală a hostname-urilor, și răspunderea cu rezultate pozitive sau negative.

Fluxul de executare al serverului secundar este similar cu cel al serverului principal, cu diferența că nu efectuează nici un forwarding la alte servere. Se acceptă conexiuni, se creează thread-uri dedicate, se primesc cereri, se validează, se verifica baza de date locală, și se transmit răspunsuri. Serverul secundar este un nod terminal care nu contactează alte servere, ci doar răspunde cu informațiile pe care le cunoaște.

Baza de date locală a serverului secundar este similar structurată cu cea a serverului principal, conținând intrări în format hostname=adresa_ip.

---

## Instalare și Rulare

Sistemul necesită Python versiunea 3.8 sau mai nouă și Docker Desktop instalat și configurat. Spațiul disponibil pe disc trebuie să fie de minim 2 GB pentru imaginile Docker.

Pașii de instalare sunt următorii. Se creează un director nou pentru proiect și se navighează în el. Se creează o structură de directoare cu trei subfolde: client, server_main, și server_secondary. În folderul client se creează fișierele client.py și cache_client.txt (inițial gol). În folderul server_main se creează fișierele server_main.py și hosts_main.txt care conține intrări inițiale. În folderul server_secondary se creează fișierele server_secondary.py și hosts_secondary.txt. În rădăcina proiectului se creează fișierele docker-compose.yml și Dockerfile.

Atunci când structura este completă, se pornesc containerele Docker cu comanda docker-compose up. Aceasta va construi imaginile Docker și va lansa containerele. Output-ul ar trebui să arate că ambele servere au pornit și așteaptă conexiuni. După aceasta, se deschide un terminal nou și se navighează în folderul client. Se execută comanda python client.py pentru a porni clientul. Se ar trebui să apară un meniu interactiv care cere utilizatorului să introducă hostname-uri.

Pentru a opri sistemul, se apasă Ctrl+C în terminalele care rulează clientul și serverele.

---

## Scenarii de Test

Sistemul a fost testat cu mai mulți scenarii care verifică funcționalitatea completă.

Scenariul 1 verifica rezolvarea din serverul principal. Se introduce un hostname care se găsește în hosts_main.txt, de exemplu google.com. Sistemul ar trebui să returneze adresa IP asociată, 8.8.8.8, și să salveze rezultatul în cache-ul client.

Scenariul 2 verifica rezolvarea cu forwarding. Se introduce un hostname care se găsește în hosts_secondary.txt dar nu în hosts_main.txt, de exemplu example.com. Serverul principal verifica local, nu găsește, contactează serverul secundar, primește răspunsul, salvează local, și transmite clientului. Clientul primește răspunsul și salvează în cache.

Scenariul 3 verifica cache-ul pozitiv. Se introduce din nou google.com imediat după scenariul 1. Clientul verifica cache-ul, găsește intrarea, și returnează răspunsul imediat fără a contacta serverul. Se observa că nu apar log-uri de contact cu serverul.

Scenariul 4 verifica tratarea domeniilor necunoscute. Se introduce un hostname care nu se găsește nici în hosts_main.txt nici în hosts_secondary.txt, de exemplu unknown.com. Ambele servere răspund negativ, iar clientul salvează intrarea ca NOT_FOUND în cache.

Scenariul 5 verifica cache-ul negativ. Se introduce din nou unknown.com imediat după scenariul 4. Clientul verifica cache-ul, găsește intrarea NOT_FOUND, și returnează imediat fără a contacta serverul.

Scenariile 6, 7, și 8 verifica robustețea sistemului. Se introduc mai mulți hostname-uri în paralel pentru a testa concurența. Se oprește temporar serverul secundar pentru a testa tratarea disconnect-ului. Se introduc hostname-uri cu format invalid pentru a testa validarea.

---

## Tratarea Cazurilor Speciale

Sistemul include mai multe mecanisme pentru a gestiona cazuri speciale și condiții de eroare.

Ciclurile infinite între servere sunt prevenite prin utilizarea unui contor de salt-uri. Fiecare cerere conține un câmp hops care se incrementează la fiecare forwarding. Constant MAX_HOPS este setat la 5. Când valoarea hops atinge MAX_HOPS, serverul nu mai contactează alte servere și trimite imediat un răspuns negativ. Aceasta asigură că nici un ciclu nu poate continua la nesfârșit.

Timeout-urile și serverele indisponibile sunt gestionate prin setarea unui timeout de 3 secunde pe socket-urile care contactează alte servere. Dacă serverul secundar nu răspunde în acest timp, excepția este capturată și se trimite un răspuns negativ clientului. Aceasta asigură că sistemul nu se blochează dacă un server devine indisponibil.

Validarea hostname-ului verifica mai mulți parametri. Lungimea hostname-ului trebuie să fie între 1 și 253 de caractere. Hostname-ul trebuie să conțină cel puțin o adresă punct. Fiecare label între puncte trebuie să fie între 1 și 63 de caractere. Fiecare caracter trebuie să fie alfanumeric sau liniuță. Aceasta asigură că doar hostname-uri valide sunt procesate de sistem.

Cache-ul negativ previne ca o interogare repetată pentru un domeniu necunoscut să contacteze din nou serverele. Atunci când un răspuns negativ este primit, intrarea se salvează în cache-ul client cu valoarea NOT_FOUND. Orice interogare viitoare pentru acel domeniu va găsi intrarea în cache și va returna imediat fără contact cu serverul.

---

## Mecanisme de Robustețe

Sistemul implementează mai multe mecanisme pentru a asigura robustețea și fiabilitatea.

Threading-ul concurent permite serverelor să gestioneze mai mulți clienți simultan. Fiecare conexiune de client este servită într-un thread separat. Dacă un client este lent, aceasta nu afectează alți clienți. Python-ul folosește Global Interpreter Lock (GIL), dar pentru operații de I/O cum ar fi socket-urile, lock-ul este eliberat, permettând paralelism real.

Persistența datelor prin fișiere text asigură că informațiile sunt salvate și disponibile chiar și după oprirea sistemului. Fiecare actualizare de cache este salvată imediat în fișier. Aceasta înseamnă că dacă procesul se opre, informațiile sunt recuperabile din fișier.

Tratarea erorilor JSON verifica dacă datele primite sunt JSON valide. Dacă datele nu sunt JSON valid, o excepție este capturată și se trimite un mesaj de eroare clientului. Aceasta asigură că o cerere malformată nu va cauza căderea serverului.

Validarea protocolului verifica dacă mesajele conțin câmpurile necesare și tipurile de date corecte. Aceasta asigură că doar mesaje valide sunt procesate.

---

## Performanță și Limitări

Sistemul a fost testat cu parametrii următori. MAX_HOPS este setat la 5, prevenind ciclurile infinite. Socket timeout pentru conexiuni inter-server este setat la 3 secunde. Buffer-ul de primire pentru socket-uri este setat la 1024 bytes, suficient pentru mesajele JSON tipice. Pool-ul de thread-uri este nelimitat, scalând pe cerere.

Performanța sistemului este limitată de viteza discului pentru operații de cache și de latența rețelei pentru comunicația inter-server. Într-o rețea locală cu Docker, latența este mai mică de 10 ms. Operații de fișier pe disc sunt în ordinul milisecundelor. Pentru o aplicație de producție, ar putea fi considerate optimizări cum ar fi Redis pentru cache sau baze de date relaționale pentru stocare.

---

## Debugging și Log-uri

Fiecare componentă a sistemului afișează log-uri prefixate pentru a facilita debugging-ul. Log-urile clientului încep cu prefixul [CLIENT]. Log-urile serverului principal încep cu [SERVER MAIN]. Log-urile serverului secundar încep cu [SERVER SECONDARY].

Log-urile afișate includ informații despre starea prelucrării. Se afișează atunci când o conexiune este acceptată, atunci când o cerere este primită, atunci când o intrare este găsită în cache, atunci când o intrare este salvată în cache, atunci când contact se face cu alt server, și atunci când un răspuns este trimis.

Analizând log-urile, se poate observa fluxul complet al procesării unei cereri. De exemplu, pentru un hostname care necesită forwarding, log-urile vor arăta: clientul face o interogare, serverul principal primește cererea și nu o găsește local, contactează serverul secundar, serverul secundar răspunde, serverul principal salvează și trimite răspunsul clientului, clientul salvează în cache.

---

## Concluzii

Proiectul demonstrează principiile fundamentale ale arhitecturii distribuită și sistemelor DNS. Implementarea include toate caracteristicile necesare pentru o demonstrație reală: comunicare între noduri, caching pe mai niveluri, tratarea erorilor, concurență, și persistență.

Sistemul arată cum o aplicație distribuită poate fi construită din componente simple. Fiecare componentă are o responsabilitate clară și comunică cu alte componente printr-un protocol simplu. Prin combinare, aceste componente formează un sistem complet care poate fi extins și mbunătățit.

Pentru aplicații de producție, ar putea fi adăugate îmbunătățiri cum ar fi: autentificare și autorizare, criptare a comunicației, monitorizare și alerte, replicare pentru disponibilitate înaltă, și interfață web. Baza conceptuală prezentată aici poate servi ca punct de plecare pentru sisteme mai complexe.

---

Versiune: 1.0
Data: Mai 2026
Status: Gata pentru evaluare