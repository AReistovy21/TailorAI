import os
import sys
import json
import requests
from requests.auth import HTTPBasicAuth

# Load from .env in current dir or parent dir (C:\Desktop\TailorAI\.env)
for candidate_dir in [os.path.dirname(os.path.abspath(__file__)), os.path.dirname(os.path.dirname(os.path.abspath(__file__)))]:
    env_path = os.path.join(candidate_dir, '.env')
    if os.path.exists(env_path):
        with open(env_path, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#') and '=' in line:
                    k, v = line.split('=', 1)
                    os.environ[k.strip()] = v.strip().strip('"').strip("'")

JIRA_SERVER = os.environ.get('JIRA_SERVER', 'https://ta1l0rs.atlassian.net').rstrip('/')
JIRA_USER = os.environ.get('JIRA_USER', 'maseandreapio@gmail.com')
JIRA_API_TOKEN = os.environ.get('JIRA_API_TOKEN')
PROJECT_KEY = "TAILOR"

if not JIRA_API_TOKEN:
    print("Error: JIRA_API_TOKEN is not set.")
    sys.exit(1)

auth = HTTPBasicAuth(JIRA_USER, JIRA_API_TOKEN)
headers = {
    'Accept': 'application/json',
    'Content-Type': 'application/json'
}

def to_adf_paragraphs(paragraphs):
    content = []
    for p in paragraphs:
        if p.strip():
            content.append({
                "type": "paragraph",
                "content": [
                    {
                        "type": "text",
                        "text": p
                    }
                ]
            })
    return {
        "version": 1,
        "type": "doc",
        "content": content
    }

print(f"[*] Connecting to Jira REST API at {JIRA_SERVER} as {JIRA_USER}...")
me_resp = requests.get(f"{JIRA_SERVER}/rest/api/3/myself", auth=auth, headers=headers, timeout=20)
if me_resp.status_code != 200:
    print(f"Failed to authenticate: {me_resp.status_code} {me_resp.text}")
    sys.exit(1)
user_data = me_resp.json()
print(f"[+] Authenticated successfully as: {user_data.get('displayName')} ({user_data.get('emailAddress')})")

print(f"[*] Verifying project '{PROJECT_KEY}'...")
proj_resp = requests.get(f"{JIRA_SERVER}/rest/api/3/project/{PROJECT_KEY}", auth=auth, headers=headers, timeout=20)
if proj_resp.status_code == 200:
    project = proj_resp.json()
    print(f"[+] Project found: ID={project.get('id')}, Key={project.get('key')}, Name={project.get('name')}")
else:
    print(f"[-] Project {PROJECT_KEY} not found: {proj_resp.status_code} {proj_resp.text}")
    sys.exit(1)

issue_types = {it['name']: it['id'] for it in project.get('issueTypes', [])}
print(f"[+] Available Issue Types: {issue_types}")

def find_by_summary(summary_text):
    safe = summary_text.replace('"', '\\"')
    jql = f'project = "{PROJECT_KEY}" AND summary ~ "\\"{safe}\\""'
    resp = requests.get(
        f"{JIRA_SERVER}/rest/api/3/search/jql",
        params={"jql": jql, "fields": "summary,issuetype,parent,labels,priority"},
        auth=auth,
        headers=headers,
        timeout=20
    )
    if resp.status_code == 200:
        for issue in resp.json().get("issues", []):
            if issue.get("fields", {}).get("summary") == summary_text:
                return issue
    return None

EPICS = [
    {
        "id": "ORCH-E1",
        "summary": "[ORCH-E1] Visual DAG Canvas & Harness Loop Engine",
        "labels": ["orchestrazione", "prototipo", "progettato", "RF1.30", "RF1.31", "RF1.32", "RNF2.16", "RNF2.17"],
        "description": [
            "Obiettivo: Permettere ad AIEngineer e User di progettare, configurare ed eseguire workflow agentici tramite un Grafo Diretto Aciclico (DAG) su canvas ReactFlow (React + Vite), garantendo nel Microkernel Python l'immutabilità del Semantic State neutrale per il Model Swap a caldo, l'esecuzione isolata via gRPC, il controllo granulare dei permessi MCP per singolo nodo, la gestione dei Quality/HITL Gates e lo streaming in tempo reale dei log e dei tag <thinking> via SSE.",
            "Requisiti coperti: RF1.30, RF1.31, RF1.32, RNF2.16, RNF2.17",
            "Fuori ambito: Agenti Daemon persistenti e auto-healing (RF1.33), Project Bridges verso Codebase/Web/Desktop (RF1.34), calcolo metriche di Drift e Optimization Advisor (RF1.35), utilizzo di linguaggi diversi da Python nel backend.",
            "Definition of Done: Rispetta context/definition-of-done.md; modifiche DB esclusivamente additive; nessuno storage su DB o in memoria di tag specifici del template LLM (<|im_start|>, <|start_header_id|>); validazione permessi MCP per singolo nodo con blocco 403 Forbidden; streaming SSE funzionante con EventSource e withCredentials senza uso di email; nessun valore cablato nel codice; test automatici (pytest e frontend) senza chiamate di rete reali e con verifica di 401, 403, caso permesso e CSRF mancante."
        ]
    },
    {
        "id": "ORCH-E2",
        "summary": "[ORCH-E2] Agenti Daemon, Monitoraggio Attivo e Self-Healing",
        "labels": ["orchestrazione", "progettato", "RF1.33", "RNF2.16", "RNF2.17"],
        "description": [
            "Obiettivo: Supportare agenti asincroni persistenti (Daemons) gestiti dal SystemAdmin e in ascolto passivo a zero inferenza LLM su log, webhook e health-check, capaci al superamento di una soglia deterministica di isolare il servizio in Maintenance Mode, eseguire un sub-DAG diagnostico/riparativo in processi Python isolati via gRPC e trasmettere un Incident Report via SSE.",
            "Requisiti coperti: RF1.33, RNF2.16, RNF2.17",
            "Fuori ambito: Modifica automatica di regole firewall o permessi RBAC da parte dei Daemon (esplicitamente vietata dai vincoli); esecuzione di inferenza LLM su log ordinari prima del trigger deterministico.",
            "Definition of Done: Rispetta context/definition-of-done.md; test unitari e d'integrazione che dimostrano zero chiamate LLM in stato idle e blocco immediato (403 Forbidden) di qualsiasi tentativo del Daemon di alterare regole firewall o RBAC; notifiche Incident Report trasmesse esclusivamente via SSE in-app; test API per 401, 403 (@require_role(\"SystemAdmin\")), caso permesso e CSRF."
        ]
    },
    {
        "id": "ORCH-E3",
        "summary": "[ORCH-E3] Project & Application Bridge: Codebase, Web, Desktop",
        "labels": ["orchestrazione", "progettato", "RF1.34", "RNF2.17"],
        "description": [
            "Obiettivo: Esporre bridge standardizzati e isolati (configurabili da SystemAdmin) per connettere gli agenti a repository di codice in sandbox (lettura AST e proposta patch), applicativi web di staging (DOM/Network/Accessibilità) e UI desktop native (API di accessibilità), governati da un Kill Switch globale azionabile da SystemAdmin o SecurityOfficer capace di revocare istantaneamente i token di sessione e terminare processi Python e chiamate MCP in corso.",
            "Requisiti coperti: RF1.34, RNF2.17",
            "Fuori ambito: Scrittura diretta su branch di produzione non isolati; accesso al sistema operativo desktop al di fuori delle API di accessibilità.",
            "Definition of Done: Rispetta context/definition-of-done.md; ogni bridge e ogni loop DAG sono vincolati a un token di validità di sessione revocabile dal pulsante 'Halt All / Emergency Stop'; test automatici con mock/fixture locali (nessuna chiamata di rete reale) e verifica di 401, 403, caso permesso e CSRF."
        ]
    },
    {
        "id": "ORCH-E4",
        "summary": "[ORCH-E4] Continuous Telemetry, Drift Detection & Setup Optimizer",
        "labels": ["orchestrazione", "progettato", "RF1.35", "RNF2.16"],
        "description": [
            "Obiettivo: Analizzare continuamente in background (telemetria Zero-Prompt) i tassi di fallimento dei tool (default > 3 consecutivi), la degradazione di qualità/lunghezza, la KLD (default > 0.1) e l'error rate per singolo nodo del DAG (default > 15%), evidenziando sul Canvas ReactFlow i nodi inefficienti tramite badge di allerta e proponendo azioni correttive spiegabili tramite l'Optimization Advisor.",
            "Requisiti coperti: RF1.35, RNF2.16",
            "Fuori ambito: Modifica autonoma non approvata della topologia del DAG da parte dell'Optimization Advisor; invio di report telemetrici tramite email o servizi cloud esterni.",
            "Definition of Done: Rispetta context/definition-of-done.md; soglie lette da configurazione/variabili d'ambiente senza valori cablati nel codice; job di calcolo drift testato con fixture deterministiche; badge di allerta renderizzati sui nodi del Visual DAG Canvas e pannello suggerimenti funzionante; test dei permessi API (401, 403, caso permesso, CSRF)."
        ]
    }
]

ITEMS = [
    {
        "id": "ORCH-01",
        "epic": "ORCH-E1",
        "type": "Story",
        "summary": "[ORCH-01] Eseguire un DAG minimo a due nodi dal Triage alla risposta finale con Semantic State neutrale (Fetta verticale E2E)",
        "labels": ["orchestrazione", "prototipo", "RF1.30", "RF1.31"],
        "description": [
            "Come utente autenticato (@require_role(\"User\") o @require_role(\"AIEngineer\")) voglio inviare un obiettivo e avviare l'esecuzione di un template DAG minimo a due nodi vedendo il Microkernel Python (Triage & Router Engine) inizializzare il grafo nello State Store, l'Orchestrator Plugin generare i sotto-task e l'Execution Scheduler eseguirli sui Worker Plugin mantenendo lo stato semantico neutrale così che il ciclo di vita base dell'Harness Loop sia verificato end-to-end.",
            "Elementi del diagramma: Triage & Router Engine, Execution Scheduler & Circuit Breaker, State Store, Orchestrator Plugin, Worker Plugin, F1, F2, F3, G1 | Dimensione: M | Dipendenze: Nessuna",
            "Criteri di accettazione (Dato / Quando / Allora):",
            "1. Dato un utente autenticato con ruolo User o AIEngineer e token CSRF valido, Quando invia un obiettivo e avvia un template DAG minimo a due nodi (F1), Allora il Triage & Router Engine nel backend Python/Flask classifica la richiesta, inizializza il DAG nello State Store invocando l'Orchestrator Plugin (F2), l'Execution Scheduler esegue in sequenza i nodi tramite il Worker Plugin (mockato nei test automatici) rispettando il budget di token (F3, G1) e salva nello State Store esclusivamente dizionari JSON semantici neutrali (role, content, tool_calls).",
            "2. Dato una richiesta di avvio DAG priva di autenticazione, con ruolo non autorizzato o priva di token CSRF, Quando viene invocato l'endpoint Flask di esecuzione, Allora il server rifiuta la chiamata con 401 Unauthorized, 403 Forbidden o errore CSRF senza istanziare alcuno stato nello State Store."
        ]
    },
    {
        "id": "ORCH-02",
        "epic": "ORCH-E1",
        "type": "Task",
        "summary": "[ORCH-02] Creare le tabelle additive per DAG, nodi, esecuzioni e Semantic State imponendo il divieto di salvare tag di template LLM",
        "labels": ["orchestrazione", "prototipo", "RF1.30", "RF1.31"],
        "description": [
            "Descrizione: Definire le nuove tabelle SQLAlchemy puramente additive (dag_workflows, dag_nodes, dag_edges, dag_executions, semantic_state_entries) compatibili con SQLite WAL e PostgreSQL, implementando un validatore rigoroso nello State Store che impedisca il salvataggio di qualsiasi tag specifico di sistema o di chat template (es. <|im_start|>, <|im_end|>, <|start_header_id|>, [INST]) e accetti solo strutture AST/JSON semantiche neutrali (role, content, tool_calls).",
            "Fatto quando (Done when): Le tabelle additive sono create senza toccare modelli esistenti, e i test unitari confermano che qualsiasi tentativo di persistere stringhe contenenti tag di chat template nel Semantic State Buffer viene rigettato prima del commit.",
            "Elementi del diagramma: State Store, Execution Scheduler & Circuit Breaker, F2, F7 | Dimensione: M | Dipendenze: ORCH-01",
            "Criteri di accettazione (Dato / Quando / Allora):",
            "1. Dato un record di stato semantico composto esclusivamente da dizionari JSON neutrali (role, content, tool_calls), Quando lo State Store lo persiste nel database tramite SQLAlchemy, Allora il salvataggio va a buon fine e le tabelle preesistenti dell'applicazione risultano intatte.",
            "2. Dato un payload destinato allo State Store che contiene tag proprietari di template LLM (es. <|im_start|> o <|start_header_id|>), Quando si tenta di salvarlo nel buffer in memoria o nel DB, Allora il validatore dello State Store solleva un errore di validazione bloccando la scrittura."
        ]
    },
    {
        "id": "ORCH-03",
        "epic": "ORCH-E1",
        "type": "Task",
        "summary": "[ORCH-03] Implementare il Triage & Router Engine con rifiuto immediato pre-allocazione GPU per permessi Suite mancanti e inserimento automatico di nodi Gate sui conflitti",
        "labels": ["orchestrazione", "progettato", "RF1.30", "RF1.32", "RNF2.17"],
        "description": [
            "Descrizione: Implementare nel Triage & Router Engine (Microkernel Python) la classificazione dell'intento (F2) e la verifica preliminare sulla matrice dei permessi a 3 vie (Ruolo_Utente, Dominio_Task, Suite_Richiesta): se l'utente non possiede i permessi per la Suite richiesta, la richiesta viene rigettata istantaneamente a livello del Core Python prima di istanziare l'Harness Loop o allocare memoria GPU; se l'intento coinvolge più domini, il task viene diviso in Worker separati; se richiede azioni distruttive su più suite, il DAG generato con l'Orchestrator Plugin inserisce obbligatoriamente un nodo Gate prima di ogni esecuzione.",
            "Fatto quando (Done when): I test unitari verificano il blocco immediato (403 Forbidden) pre-allocazione GPU per suite non autorizzate, la separazione dei worker multi-dominio e l'inserimento forzato del nodo Gate per task distruttivi cross-suite.",
            "Elementi del diagramma: Triage & Router Engine, State Store, Orchestrator Plugin, F2 | Dimensione: M | Dipendenze: ORCH-02",
            "Criteri di accettazione (Dato / Quando / Allora):",
            "1. Dato un utente con ruolo SystemAdmin ma privo del ruolo HR_Auditor che invia un prompt richiedendo dati retributivi della suite H.R., Quando il Triage & Router Engine analizza la richiesta (F2), Allora la rigetta istantaneamente con 403 Forbidden prima di inizializzare il DAG nello State Store o contattare i processi Worker GPU.",
            "2. Dato un utente autorizzato che invia un macro-task con azioni distruttive su due suite (es. H.R. e IT), Quando il Triage & Router Engine e l'Orchestrator Plugin costruiscono il DAG (F2), Allora il grafo risultante contiene due Worker separati per dominio e un nodo obbligatorio di tipo Gate (HITL) anteposto a ciascuna azione distruttiva."
        ]
    },
    {
        "id": "ORCH-04",
        "epic": "ORCH-E1",
        "type": "Task",
        "summary": "[ORCH-04] Realizzare l'Execution Scheduler con IPC gRPC (Protobuf) verso processi Python separati, Token Budget, Max Retries e Global Timeout configurabili",
        "labels": ["orchestrazione", "prototipo", "RF1.30", "RNF2.17"],
        "description": [
            "Descrizione: Implementare nel Core Python l'Execution Scheduler & Circuit Breaker che gestisce l'ordinamento topologico del DAG, invoca i Plugin (Orchestrator, Worker, Critic) in esecuzione come processi Python separati tramite chiamate di rete gRPC con Protobuf isolate e autenticate (F3, G4), controlla il consumo del budget di token per nodo e interrompe automaticamente i loop ReAct quando viene raggiunto il limite configurabile di tentativi (max_retries, default 3 da env/config, mai cablato) o il global_timeout (default 300s da env/config) (G1, D3).",
            "Fatto quando (Done when): Lo Scheduler comunica con i processi Python dei Plugin via gRPC/Protobuf allegando credenziali per-task (G4), gestisce senza danni al processo Flask principale la chiusura improvvisa del socket gRPC in caso di crash/OOM del Worker, e arresta qualsiasi nodo che superi max_retries, token_budget o global_timeout letti da configurazione.",
            "Elementi del diagramma: Execution Scheduler & Circuit Breaker, Worker Plugin, F3, F4, G1, G4 | Dimensione: M | Dipendenze: ORCH-02",
            "Criteri di accettazione (Dato / Quando / Allora):",
            "1. Dato un nodo del DAG configurato con max_retries (default 3 da configurazione) e global_timeout (default 300s da configurazione) (G1), Quando il processo Worker Plugin riceve errori consecutivi dal tool (es. TOOL_TIMEOUT) superando il limite di retry, eccede il budget di token/timeout globale oppure va in crash per OOM chiudendo il canale gRPC, Allora il Circuit Breaker dello Scheduler interrompe il loop ReAct, marca il nodo come fallito e rilascia le risorse senza far cadere il server Flask principale.",
            "2. Dato una chiamata IPC gRPC tra Core Python e processo Plugin priva del token di autenticazione interna del task (G4), Quando il processo Plugin o il Core riceve il messaggio Protobuf, Allora la chiamata viene rifiutata con stato gRPC UNAUTHENTICATED."
        ]
    },
    {
        "id": "ORCH-05",
        "epic": "ORCH-E1",
        "type": "Task",
        "summary": "[ORCH-05] Implementare il formattatore Just-in-Time dei template LLM, il sanitizzatore di contesto inter-dominio e il TTL configurabile con secure wipe",
        "labels": ["orchestrazione", "prototipo", "RF1.30", "RF1.31", "RNF2.17"],
        "description": [
            "Descrizione: Realizzare il componente di formattazione al volo ('just-in-time', logica LiteLLM-like di F3) che converte l'AST/JSON neutrale dello State Store nel template specifico del modello assegnato al nodo (es. Llama, Qwen) solo nell'istante di invio via gRPC al nodo GPU senza mai salvarlo nello State Store, e implementare l'isolamento/sanificazione del contesto quando due nodi consecutivi appartengono a Suite diverse (es. da Finance a IT), più il Garbage Collector con TTL configurabile da env/config (TTL_HR default 2h, TTL_IT default 24h, nessun valore cablato) e secure wipe alla scadenza.",
            "Fatto quando (Done when): Lo stesso Semantic State JSON viene formattato al volo in template Llama o Qwen senza mutare il buffer, il passaggio da un nodo Finance a un nodo IT senza Bridge Inter-Dominio rimuove i dati finanziari grezzi, e il Garbage Collector esegue il secure wipe allo scadere di TTL_HR / TTL_IT.",
            "Elementi del diagramma: Execution Scheduler & Circuit Breaker, State Store, Worker Plugin, F3, F7 | Dimensione: M | Dipendenze: ORCH-02, ORCH-04",
            "Criteri di accettazione (Dato / Quando / Allora):",
            "1. Dato uno storico conversazionale e di tool_calls salvato come JSON neutrale nello State Store, Quando lo Scheduler instrada il sotto-task via gRPC a un Worker con modello Llama e poi a uno con modello Qwen (F3, F7), Allora ciascun Worker riceve il prompt formattato secondo il proprio template nativo mentre il contenuto dello State Store rimane invariato e privo di tag specifici.",
            "2. Dato un DAG in cui lo Step 1 opera sulla suite Finance e lo Step 2 opera sulla suite IT senza un Bridge Inter-Dominio autorizzato (o un buffer semantico H.R. che raggiunge il TTL_HR configurato, default 2h), Quando il contesto passa allo Step 2 o scade il TTL, Allora il Microkernel sanifica i dati finanziari grezzi prima dell'invio al Worker IT ed esegue il secure wipe del buffer scaduto."
        ]
    },
    {
        "id": "ORCH-06",
        "epic": "ORCH-E1",
        "type": "Story",
        "summary": "[ORCH-06] Costruire il Visual DAG Canvas (ReactFlow su React + Vite) per creare nodi, collegamenti e configurare modelli, permessi tool e budget",
        "labels": ["orchestrazione", "prototipo", "RF1.30"],
        "description": [
            "Come AIEngineer (@require_role(\"AIEngineer\")) voglio creare da zero e modificare visualmente un workflow su un Canvas a blocchi basato su ReactFlow nella SPA React + Vite (D1, R1), aggiungendo nodi (modello, tool, gate, contesto), collegandoli in un Grafo Diretto Aciclico (DAG) e configurando per ciascun nodo il modello assegnato, i permessi granulari sui tool (Read/Write/Execute) e i limiti di budget token e max retries (G1) così che io possa definire le regole di ogni singolo step del task (F1).",
            "Elementi del diagramma: Visual DAG Canvas (ReactFlow: nodi modello, tool, gate, contesti), F1, G1 | Dimensione: M | Dipendenze: ORCH-01, ORCH-04",
            "Criteri di accettazione (Dato / Quando / Allora):",
            "1. Dato un utente autenticato con ruolo AIEngineer sul Visual DAG Canvas, Quando trascina e collega i nodi e configura per ciascuno il modello LLM, i permessi tool abilitati e il budget di token/retry (F1, G1), Allora il canvas valida l'assenza di cicli (garantendo che il grafo sia un DAG valido) e salva la configurazione sul backend Flask tramite chiamata protetta da @require_role(\"AIEngineer\"), cookie HttpOnly e token CSRF.",
            "2. Dato un utente con ruolo User (autorizzato solo a eseguire template DAG già pronti e non a crearli/modificarli da zero) oppure un utente che tenta di creare un ciclo nel grafo, Quando prova a salvare una modifica strutturale del DAG, Allora il backend rifiuta la richiesta con 403 Forbidden (per ruolo User) o 400/422 (per grafo ciclico)."
        ]
    },
    {
        "id": "ORCH-07",
        "epic": "ORCH-E1",
        "type": "Story",
        "summary": "[ORCH-07] Applicare nel MCP Gateway il controllo permessi per singolo nodo, il vincolo trust_level = HIGH, il Data Masking e l'Audit Log immutabile",
        "labels": ["orchestrazione", "progettato", "RF1.30", "RNF2.17"],
        "description": [
            "Come SystemAdmin, QuantOps o Auditor voglio che il MCP Gateway centrale nel Core Python verifichi i permessi RBAC e tool (Read/Write/Execute) per singolo nodo del DAG e per singolo task (F4), richieda l'autorizzazione esplicita di @require_role(\"SystemAdmin\") o @require_role(\"QuantOps\") per abilitare tool con accesso di scrittura (RNF2.17), imponga nodi GPU con trust_level = HIGH e Data Masking per le suite H.R. e Finance, blocchi le scritture Finance senza firma 2FA dello Stakeholder e registri un record di audit immutabile per ogni invocazione così che nessun processo Worker Python possa mai scavalcare le partizioni di sicurezza aziendali.",
            "Elementi del diagramma: MCP Gateway (Firewall per tool), Worker Plugin, F4, G1, G4 | Dimensione: M | Dipendenze: ORCH-03, ORCH-04",
            "Criteri di accettazione (Dato / Quando / Allora):",
            "1. Dato un processo Worker Plugin su un nodo del DAG in cui un tool MCP non è abilitato (oppure richiede scrittura senza autorizzazione SystemAdmin/QuantOps, o scrittura Finance senza sblocco 2FA Stakeholder, o esecuzione H.R./Finance su un nodo con trust_level = LOW), Quando il Worker invia la chiamata gRPC al MCP Gateway (F4), Allora il Gateway rifiuta l'azione con 403 Forbidden, interrompe il task se si tratta di violazione di sicurezza e registra l'esito nel record immutabile {id_task, suite_target, tool_chiamato, hash_stato_semantico, id_modello_worker, utente_richiedente, esito} (allegando l'hash giustificativo crittografico per le decisioni inter-suite).",
            "2. Dato un tool MCP autorizzato nel nodo corrente che fallisce per un problema transitorio dell'infrastruttura esterna, Quando il server MCP stateless risponde al MCP Gateway (F4), Allora restituisce un codice di errore standardizzato (es. TOOL_TIMEOUT) permettendo al loop ReAct del Worker di ritentare fino al max_retries configurato del nodo (G1)."
        ]
    },
    {
        "id": "ORCH-08",
        "epic": "ORCH-E1",
        "type": "Story",
        "summary": "[ORCH-08] Eseguire il Model Swap a caldo nel Microkernel Python preservando e riformattando il Semantic State in tempo reale",
        "labels": ["orchestrazione", "prototipo", "RF1.31"],
        "description": [
            "Come utente (@require_role(\"User\") o @require_role(\"AIEngineer\")) voglio poter cambiare il modello LLM assegnato a un nodo (es. da Llama a Qwen) mentre il DAG è in esecuzione o in pausa su un Gate senza perdere il contesto maturato finora così che il sistema re-inietti lo storico neutrale adattandolo in tempo reale al template del nuovo modello (F7).",
            "Elementi del diagramma: Execution Scheduler & Circuit Breaker, State Store, Worker Plugin, F7 | Dimensione: M | Dipendenze: ORCH-05",
            "Criteri di accettazione (Dato / Quando / Allora):",
            "1. Dato un DAG in esecuzione o in pausa il cui State Store contiene l'AST neutrale dei turni precedenti e dei risultati dei tool, Quando un utente con ruolo User o AIEngineer invia il comando di Model Swap da un modello A (es. Llama) a un modello B (es. Qwen) (F7), Allora il Core Python aggiorna la destinazione del nodo, recupera l'intero Semantic State neutrale e lo riformatta in tempo reale secondo il template del modello B senza perdere alcun messaggio o risultato tool.",
            "2. Dato una richiesta di Model Swap verso un modello non esistente, non compatibile con il trust_level richiesto dal dominio del task, inviata da un utente non autenticato (401) o priva di token CSRF valido, Quando il server Flask valida la richiesta, Allora rifiuta lo swap lasciando inalterato il modello corrente e lo stato del DAG."
        ]
    },
    {
        "id": "ORCH-09",
        "epic": "ORCH-E1",
        "type": "Story",
        "summary": "[ORCH-09] Selezionare e cambiare il modello a caldo dall'interfaccia Visual DAG Canvas",
        "labels": ["orchestrazione", "prototipo", "RF1.31"],
        "description": [
            "Come utente (@require_role(\"User\") o @require_role(\"AIEngineer\")) voglio poter aprire il selettore del modello direttamente sul nodo del Visual DAG Canvas durante un'esecuzione attiva o in pausa (es. su un nodo Gate) e selezionare un nuovo LLM così che il cambio modello a caldo (F7) sia immediato e visibile sull'interfaccia React.",
            "Elementi del diagramma: Visual DAG Canvas (ReactFlow: nodi modello, tool, gate, contesti), State Store, F7 | Dimensione: S | Dipendenze: ORCH-06, ORCH-08",
            "Criteri di accettazione (Dato / Quando / Allora):",
            "1. Dato un workflow attivo o in pausa visualizzato sul Visual DAG Canvas, Quando l'utente (User o AIEngineer) cambia il modello dal menu del nodo e conferma (F7), Allora la UI invia la richiesta PATCH/POST con token CSRF, aggiorna l'etichetta del modello sul nodo ReactFlow e mostra nello stream dei log l'avvenuto passaggio semantico al nuovo LLM senza azzerare la conversazione.",
            "2. Dato un utente non autenticato o privo dei ruoli User/AIEngineer su quel workflow, Quando tenta di cambiare il modello sul Canvas o via API, Allora la chiamata viene respinta dal server con 401 o 403 Forbidden."
        ]
    },
    {
        "id": "ORCH-10",
        "epic": "ORCH-E1",
        "type": "Story",
        "summary": "[ORCH-10] Sospendere l'esecuzione del DAG sui nodi Quality/HITL Gate e supportare la validazione automatica tramite Critic Plugin via gRPC",
        "labels": ["orchestrazione", "progettato", "RF1.32"],
        "description": [
            "Come responsabile del workflow voglio che prima di azioni critiche (es. scrittura su Jira, transizione di stato a 'Done', modifica DB) l'Execution Scheduler fermi automaticamente il DAG sul nodo Gate (F5) inviando una notifica via SSE alla UI, oppure proceda in automatico se il nodo Gate è configurato con regole deterministiche o valutazione del processo Critic Plugin (via gRPC) e l'output le supera (F6).",
            "Elementi del diagramma: Execution Scheduler & Circuit Breaker, Critic Plugin (Valutatore qualità deterministico/LLM), Terminale SSE, F5, F6 | Dimensione: M | Dipendenze: ORCH-04",
            "Criteri di accettazione (Dato / Quando / Allora):",
            "1. Dato un DAG in cui un Worker completa uno step seguito da un nodo Gate configurato in modalità manuale (HITL), Quando il flusso raggiunge il nodo Gate (F5), Allora l'Execution Scheduler mette il DAG nello stato in_pausa_gate, non esegue il tool critico successivo e invia immediatamente una notifica in-app via SSE alla UI indicando il ruolo di dominio richiesto per lo sblocco.",
            "2. Dato un nodo Gate configurato per l'approvazione automatica tramite regole deterministiche o Critic Plugin isolato via gRPC (F6), Quando il Critic Plugin valuta positivamente l'output dello step precedente, Allora lo Scheduler sblocca il Gate e procede al nodo successivo; se invece il Critic Plugin boccia l'output, il DAG resta bloccato sul Gate chiedendo l'intervento umano del responsabile di dominio."
        ]
    },
    {
        "id": "ORCH-11",
        "epic": "ORCH-E1",
        "type": "Story",
        "summary": "[ORCH-11] Ispezionare, modificare il payload, approvare o rigettare un nodo Gate (HITL) dal Visual DAG Canvas con ruolo dinamico per dominio",
        "labels": ["orchestrazione", "progettato", "RF1.32"],
        "description": [
            "Come responsabile del dominio del nodo Gate (controllato dinamicamente tramite @require_role, es. HR_Auditor per un gate H.R., IT_Manager per un gate IT) voglio cliccare su un nodo Gate in attesa sul Visual DAG Canvas per ispezionare il payload proposto dall'agente, modificarlo se necessario, approvarlo o rigettarlo (F6) così che nessuna azione critica nel mio dominio venga eseguita senza la mia approvazione.",
            "Elementi del diagramma: Visual DAG Canvas (ReactFlow: nodi modello, tool, gate, contesti), Execution Scheduler & Circuit Breaker, F5, F6 | Dimensione: M | Dipendenze: ORCH-06, ORCH-10",
            "Criteri di accettazione (Dato / Quando / Allora):",
            "1. Dato un DAG fermo su un nodo Gate HITL associato a uno specifico dominio (es. H.R. o IT) (F5), Quando l'utente munito del corrispondente ruolo di dominio (@require_role(\"HR_Auditor\") per H.R., @require_role(\"IT_Manager\") per IT) apre il pannello del Gate sul Canvas, modifica il payload JSON dell'azione e clicca su 'Approva' (F6), Allora il backend Flask (verificati il ruolo dinamico del dominio e il token CSRF) aggiorna il Semantic State con il payload modificato, registra l'approvazione nell'audit log e fa ripartire l'Execution Scheduler verso il nodo successivo.",
            "2. Dato un nodo Gate di dominio H.R. in attesa, Quando un utente privo del ruolo HR_Auditor (es. un IT_Manager o un User semplice) tenta di approvarlo o rigettarlo, Allora il server risponde con 403 Forbidden e il Gate resta bloccato."
        ]
    },
    {
        "id": "ORCH-12",
        "epic": "ORCH-E1",
        "type": "Task",
        "summary": "[ORCH-12] Filtrare e trasmettere in tempo reale via SSE i log di esecuzione e i tag <thinking> dallo stream gRPC escludendoli dalla risposta finale e vietando email nel Core",
        "labels": ["orchestrazione", "prototipo", "RNF2.16", "RF1.30"],
        "description": [
            "Descrizione: Realizzare nel backend Flask la pipeline di filtro e streaming Server-Sent Events (RNF2.16, G3) alimentata dallo streaming bidirezionale gRPC dei Worker Plugin: intercetta in tempo reale tutti i log di esecuzione dell'Harness e i blocchi interni di ragionamento (es. <thinking>...</thinking>) generati dal modello durante il loop ReAct, li trasmette via SSE ai client autenticati (withCredentials, origin CORS esplicito, mai *), li rimuove completamente dal testo della risposta definitiva salvata nella chat e impedisce qualsiasi invio di email o chiamate a sistemi di notifica esterni dal Core.",
            "Fatto quando (Done when): I token dentro <thinking> ricevuti dallo stream gRPC del Worker vengono emessi come eventi SSE dedicati (event: thinking) in tempo reale, il messaggio finale dell'assistente non contiene mai tag <thinking> né il loro contenuto, e il Core non importa né invoca alcun client SMTP/email.",
            "Elementi del diagramma: Execution Scheduler & Circuit Breaker, Terminale SSE (Log real-time e tag <thinking>), F5, G3 | Dimensione: M | Dipendenze: ORCH-04",
            "Criteri di accettazione (Dato / Quando / Allora):",
            "1. Dato un processo Worker Plugin che durante un loop ReAct invia sullo stream gRPC step di ragionamento racchiusi in <thinking>...</thinking> seguiti dalla risposta finale, Quando lo stream viene processato dal Core Flask, Allora i frammenti <thinking> vengono inviati in tempo reale sul canale SSE in-app (G3) e il testo della risposta definitiva della chat non contiene alcun tag <thinking> né il relativo testo di ragionamento.",
            "2. Dato una connessione SSE aperta da un client non autenticato o da un origin non autorizzato nella configurazione CORS, Quando tenta di sottoscrivere lo stream SSE del DAG, Allora il server rifiuta la connessione con 401 Unauthorized o blocco CORS."
        ]
    },
    {
        "id": "ORCH-13",
        "epic": "ORCH-E1",
        "type": "Story",
        "summary": "[ORCH-13] Visualizzare il Terminale SSE in-app con log real-time e blocchi <thinking> ispezionabili",
        "labels": ["orchestrazione", "prototipo", "RNF2.16"],
        "description": [
            "Come utente autenticato voglio visualizzare nell'interfaccia React + Vite un Terminale SSE collegato via EventSource con withCredentials che mostri in tempo reale i log di avanzamento dei nodi, gli avvisi dei Gate e i pensieri <thinking> del modello separati dalla risposta finale così che io abbia piena trasparenza sul ragionamento dell'agente senza inquinare l'output della chat (RNF2.16, G3).",
            "Elementi del diagramma: Terminale SSE (Log real-time e tag <thinking>), F5, F8, G3 | Dimensione: S | Dipendenze: ORCH-06, ORCH-12",
            "Criteri di accettazione (Dato / Quando / Allora):",
            "1. Dato un'esecuzione DAG attiva e l'utente autenticato sulla vista del workflow, Quando il backend trasmette eventi SSE di log, pensieri <thinking> e notifiche Gate (F5, G3), Allora il Terminale SSE li visualizza in tempo reale (con sezioni distinguibili/collassabili per <thinking>) mentre la risposta finale della chat mostra esclusivamente l'output pulito.",
            "2. Dato un evento H.R. o Finance sottoposto a Data Masking, Quando viene visualizzato nel Terminale SSE, Allora nessun dato PII, sanitario o retributivo in chiaro compare nei log del terminale."
        ]
    },
    {
        "id": "ORCH-14",
        "epic": "ORCH-E2",
        "type": "Task",
        "summary": "[ORCH-14] Implementare il Daemon Manager in ascolto passivo a consumo zero di inferenza LLM fino allo scatto del trigger deterministico",
        "labels": ["orchestrazione", "progettato", "RF1.33", "RNF2.17"],
        "description": [
            "Descrizione: Implementare nel Core Python il Daemon Manager che registra sentinelle asincrone persistenti agganciate a stream passivi di eventi (log stream, webhook, health-check, secondo D4) con il vincolo architetturale che nessuna chiamata di inferenza LLM venga mai eseguita su eventi o log irrilevanti: l'inferenza si attiva esclusivamente dopo che una regola deterministica configurabile (regex, soglia numerica o status HTTP come 500) ha fatto scattare l'allarme (F8).",
            "Fatto quando (Done when): I test automatici su uno stream di migliaia di righe di log normali confermano esattamente 0 chiamate gRPC al motore LLM/Worker, e l'attivazione del Worker avviene solo sul messaggio che soddisfa la regex/soglia/status HTTP configurata.",
            "Elementi del diagramma: Daemon Manager (Sentinelle passive e trigger d'allarme), F8 | Dimensione: M | Dipendenze: ORCH-04",
            "Criteri di accettazione (Dato / Quando / Allora):",
            "1. Dato un Daemon attivo in ascolto passivo su uno stream di log o health-check (D4), Quando fluiscono eventi che non soddisfano la regex, la soglia di anomalia o lo status HTTP (es. 200 OK), Allora il Daemon Manager li filtra a livello deterministico con zero chiamate di inferenza LLM e zero allocazione di memoria GPU.",
            "2. Dato un evento in ingresso che supera la soglia configurata o corrisponde allo status HTTP 500 / regex di errore, Quando il Daemon Manager lo rileva (F8), Allora fa scattare il trigger d'allarme per avviare la procedura di isolamento e diagnosi."
        ]
    },
    {
        "id": "ORCH-15",
        "epic": "ORCH-E2",
        "type": "Story",
        "summary": "[ORCH-15] Isolare il servizio in Maintenance Mode, eseguire il sub-DAG di auto-healing con blocco modifiche Firewall/RBAC ed emettere l'Incident Report via SSE",
        "labels": ["orchestrazione", "progettato", "RF1.33", "RNF2.16", "RNF2.17"],
        "description": [
            "Come SystemAdmin voglio che, allo scattare di un'anomalia rilevata dal Daemon Manager, il sistema metta automaticamente il servizio target in Maintenance Mode, istanzi un sub-DAG diagnostico via gRPC per raccogliere telemetria e tentare script di riparazione consentiti (impedendo categoricamente al Daemon di modificare regole firewall, permessi RBAC o accedere a suite diverse come H.R.) e chiuda l'allerta inviando un Incident Report in-app via SSE (F8).",
            "Elementi del diagramma: Daemon Manager (Sentinelle passive e trigger d'allarme), Execution Scheduler & Circuit Breaker, MCP Gateway, Terminale SSE, F8, G3 | Dimensione: M | Dipendenze: ORCH-07, ORCH-12, ORCH-14",
            "Criteri di accettazione (Dato / Quando / Allora):",
            "1. Dato lo scatto di un trigger d'allarme nel Daemon Manager (F8), Quando parte la procedura di auto-healing, Allora il target viene isolato in Maintenance Mode, lo Scheduler esegue il sub-DAG diagnostico/riparativo e al termine trasmette l'Incident Report completo alla UI tramite SSE (G3) senza inviare email.",
            "2. Dato un Daemon di auto-healing in esecuzione che tenta di invocare un tool per modificare regole di firewall, alterare permessi RBAC oppure interrogare una Suite fuori dal proprio dominio (es. un Daemon IT che tenta di accedere alla Suite H.R.), Quando la richiesta passa dal MCP Gateway, Allora l'operazione viene bloccata con 403 Forbidden e il tentativo viene annotato nell'Incident Report e nell'audit log."
        ]
    },
    {
        "id": "ORCH-16",
        "epic": "ORCH-E2",
        "type": "Story",
        "summary": "[ORCH-16] Configurare, attivare e monitorare gli Agenti Daemon e i relativi Incident Report dall'interfaccia (SystemAdmin)",
        "labels": ["orchestrazione", "progettato", "RF1.33", "RNF2.16"],
        "description": [
            "Come SystemAdmin (@require_role(\"SystemAdmin\")) voglio configurare dall'interfaccia React le sorgenti di ascolto passivo (webhook, log stream, health-check) e le soglie deterministiche di attivazione dei Daemon, visualizzandone lo stato (In ascolto passivo, Allarme / Maintenance Mode, Disattivato) e gli Incident Report ricevuti via SSE (F8).",
            "Elementi del diagramma: Pannello di Setup Progetti e Bridge, Daemon Manager, Terminale SSE, F8 | Dimensione: S | Dipendenze: ORCH-13, ORCH-15",
            "Criteri di accettazione (Dato / Quando / Allora):",
            "1. Dato un utente autenticato con ruolo SystemAdmin nel pannello di configurazione dei Daemon, Quando crea o attiva un Daemon specificando sorgente passiva e regola deterministica di trigger (regex, soglia, status HTTP), Allora il backend Flask salva la configurazione (protetta da @require_role(\"SystemAdmin\") e CSRF) e mostra il Daemon in stato In ascolto passivo (0 LLM token).",
            "2. Dato un utente privo del ruolo SystemAdmin (es. User o AIEngineer) o una richiesta priva di token CSRF, Quando tenta di creare, modificare o disattivare un Daemon, Allora il server rifiuta la richiesta con 403 Forbidden (o errore CSRF)."
        ]
    },
    {
        "id": "ORCH-17",
        "epic": "ORCH-E3",
        "type": "Story",
        "summary": "[ORCH-17] Implementare il Kill Switch Globale ('Halt All / Emergency Stop') azionabile da SystemAdmin o SecurityOfficer con revoca token, arresto processi Python e taglio dei Bridge",
        "labels": ["orchestrazione", "progettato", "RF1.34", "RF1.30", "RNF2.17"],
        "description": [
            "Come SystemAdmin o SecurityOfficer (@require_role(\"SystemAdmin\", \"SecurityOfficer\")) voglio disporre del comando globale 'Halt All / Emergency Stop' (Kill Switch) che revoca istantaneamente il token di validità di sessione da cui dipendono tutti i loop DAG attivi e tutte le integrazioni Bridge (Codebase, Web, Desktop), terminando immediatamente i processi Python Worker associati e annullando le chiamate gRPC/MCP in sospeso (G2) così che io possa recidere ogni accesso esterno o computazione in qualsiasi istante.",
            "Elementi del diagramma: Execution Scheduler & Circuit Breaker, MCP Gateway, Pannello di Setup Progetti e Bridge, Codebase Mount, Web App Inspector, Desktop App Bridge, G2 | Dimensione: M | Dipendenze: ORCH-04, ORCH-07",
            "Criteri di accettazione (Dato / Quando / Allora):",
            "1. Dato uno o più DAG in esecuzione, processi Python Worker Plugin attivi, chiamate gRPC/MCP in corso e Bridge (Codebase, Web, Desktop) montati e vincolati al token di validità di sessione, Quando un utente con ruolo SystemAdmin o SecurityOfficer aziona il Kill Switch globale (G2), Allora il Core revoca immediatamente il token, termina istantaneamente i processi Python associati, annulla tutte le chiamate gRPC/MCP in sospeso, smonta i Bridge e notifica via SSE l'arresto di emergenza.",
            "2. Dato un utente privo dei ruoli SystemAdmin o SecurityOfficer che tenta di invocare l'endpoint del Kill Switch (oppure un processo Worker residuo che tenta di usare un token appena revocato), Quando il server Flask / MCP Gateway riceve la richiesta, Allora la rifiuta istantaneamente con 403 Forbidden senza eseguire alcuna azione."
        ]
    },
    {
        "id": "ORCH-18",
        "epic": "ORCH-E3",
        "type": "Story",
        "summary": "[ORCH-18] Realizzare il Codebase Bridge in Git Sandbox per lettura AST e proposizione di patch senza scrittura su branch protetti",
        "labels": ["orchestrazione", "progettato", "RF1.34", "RNF2.17"],
        "description": [
            "Come SystemAdmin voglio montare e configurare un repository locale o remoto tramite il Codebase Mount in una sandbox isolata così che gli agenti eseguano la lettura dell'AST e propongano patch esclusivamente su branch isolati (Sandbox) sotto il controllo del MCP Gateway e del Kill Switch globale (G2).",
            "Elementi del diagramma: Codebase Mount (AST, Git Sandbox), MCP Gateway, Pannello di Setup Progetti e Bridge, F4, G2 | Dimensione: M | Dipendenze: ORCH-07, ORCH-17",
            "Criteri di accettazione (Dato / Quando / Allora):",
            "1. Dato un repository montato da un SystemAdmin tramite Codebase Mount con token di sessione attivo e permessi abilitati nel nodo DAG, Quando il processo Worker invoca via gRPC i tool del bridge per leggere l'AST o generare una patch (F4), Allora l'operazione avviene esclusivamente su un branch isolato di sandbox applicando il rate limit configurato per la Suite IT.",
            "2. Dato un tentativo dell'agente di scrivere direttamente su un branch principale/protetto (es. main/master) o di operare dopo la revoca del token da parte del Kill Switch (G2), Quando il MCP Gateway o il Codebase Mount intercetta la richiesta, Allora l'operazione viene bloccata con 403 Forbidden."
        ]
    },
    {
        "id": "ORCH-19",
        "epic": "ORCH-E3",
        "type": "Story",
        "summary": "[ORCH-19] Realizzare il Web Bridge (Web App Inspector) per l'ispezione DOM, Network e Accessibilità di un'app web di staging",
        "labels": ["orchestrazione", "progettato", "RF1.34", "RNF2.17"],
        "description": [
            "Come SystemAdmin voglio connettere TailorAI al DOM, al traffico Network e all'albero di accessibilità di un'applicazione web di staging tramite il Web App Inspector così che gli agenti autorizzati nel DAG possano analizzare e verificare il comportamento dell'interfaccia web di staging in modo isolato e revocabile (G2).",
            "Elementi del diagramma: Web App Inspector (DOM/Network), MCP Gateway, Pannello di Setup Progetti e Bridge, F4, G2 | Dimensione: M | Dipendenze: ORCH-17",
            "Criteri di accettazione (Dato / Quando / Allora):",
            "1. Dato un URL di staging autorizzato nella whitelist configurata dal SystemAdmin e un token di sessione valido, Quando un nodo del DAG con permesso sul Web App Inspector interroga il DOM o l'albero di accessibilità (F4), Allora il bridge restituisce la struttura richiesta passando attraverso il MCP Gateway (usando fixture statiche nei test automatici senza chiamate di rete reali).",
            "2. Dato un tentativo del Worker di connettersi a un URL non di staging/fuori whitelist o privo del permesso nel nodo DAG corrente, Quando la chiamata passa dal MCP Gateway, Allora viene bloccata con 403 Forbidden."
        ]
    },
    {
        "id": "ORCH-20",
        "epic": "ORCH-E3",
        "type": "Story",
        "summary": "[ORCH-20] Realizzare il Desktop Bridge limitato strettamente alle API di accessibilità della UI nativa",
        "labels": ["orchestrazione", "progettato", "RF1.34", "RNF2.17"],
        "description": [
            "Come SystemAdmin voglio configurare il Desktop App Bridge per permettere agli agenti autorizzati di interagire con una UI nativa limitando rigorosamente l'accesso alle sole API di accessibilità e vincolandolo al token del Kill Switch globale così che nessun agente possa eseguire comandi arbitrari di sistema fuori dal perimetro consentito.",
            "Elementi del diagramma: Desktop App Bridge (UI Accessibility), MCP Gateway, Pannello di Setup Progetti e Bridge, F4, G2 | Dimensione: M | Dipendenze: ORCH-17",
            "Criteri di accettazione (Dato / Quando / Allora):",
            "1. Dato un'applicazione desktop target registrata dal SystemAdmin e un nodo DAG con permesso esplicito sul Desktop App Bridge, Quando il Worker interroga o aziona un controllo UI tramite le API di accessibilità (F4), Allora il bridge esegue l'operazione solo se il token di sessione del Kill Switch (G2) è valido e l'azione rientra nei permessi Read/Write/Execute del nodo.",
            "2. Dato un tentativo del Worker di accedere a funzioni di sistema esterne alle API di accessibilità o su una finestra non autorizzata, Quando il MCP Gateway / Desktop App Bridge valida la chiamata, Allora la blocca immediatamente con 403 Forbidden."
        ]
    },
    {
        "id": "ORCH-21",
        "epic": "ORCH-E3",
        "type": "Story",
        "summary": "[ORCH-21] Costruire il Pannello di Setup Progetti e Bridge (SystemAdmin) con pulsante globale 'Halt All / Emergency Stop' (SystemAdmin / SecurityOfficer)",
        "labels": ["orchestrazione", "progettato", "RF1.34"],
        "description": [
            "Come SystemAdmin voglio configurare i collegamenti ai Bridge (Codebase, Web, Desktop) nel Pannello di Setup Progetti e Bridge, e come SystemAdmin o SecurityOfficer voglio avere sempre visibile nell'interfaccia il pulsante di emergenza 'Halt All / Emergency Stop' così da poter attivare/disattivare i bridge e azionare il Kill Switch globale con un solo clic (G2).",
            "Elementi del diagramma: Pannello di Setup Progetti e Bridge, Visual DAG Canvas, G2 | Dimensione: S | Dipendenze: ORCH-17, ORCH-18, ORCH-19, ORCH-20",
            "Criteri di accettazione (Dato / Quando / Allora):",
            "1. Dato un utente autenticato con ruolo SystemAdmin o SecurityOfficer, Quando clicca sul pulsante 'Halt All / Emergency Stop' (G2), Allora il frontend React invia immediatamente la richiesta POST (con token CSRF) all'endpoint del Kill Switch, aggiorna lo stato di tutti i Bridge a Disconnesso e mostra la conferma dell'interruzione di tutti i DAG e processi Python attivi.",
            "2. Dato un utente nel Pannello di Setup Progetti e Bridge, Quando configura un Codebase, Web o Desktop Bridge, Allora il salvataggio è consentito esclusivamente al ruolo @require_role(\"SystemAdmin\") con CSRF valido, mentre utenti con altri ruoli ricevono 403 Forbidden."
        ]
    },
    {
        "id": "ORCH-22",
        "epic": "ORCH-E4",
        "type": "Task",
        "summary": "[ORCH-22] Raccogliere la telemetria Zero-Prompt per nodo (tassi di fallimento tool, error rate, lunghezza/qualità e KLD)",
        "labels": ["orchestrazione", "progettato", "RF1.35", "RNF2.16"],
        "description": [
            "Descrizione: Implementare la raccolta telemetrica continua in background (Zero-Prompt Telemetry, senza inviare prompt aggiuntivi o dati a servizi esterni) e le relative tabelle additive SQLAlchemy (node_telemetry_metrics, drift_alerts) per registrare a ogni esecuzione di nodo: tasso di fallimento dei tool (inclusi i fallimenti consecutivi), numero di retry effettuati, error rate del nodo, latenza/lunghezza delle risposte e metrica di deriva (KLD / degradazione di qualità rispetto alla baseline) (F9).",
            "Fatto quando (Done when): Ogni esecuzione di un nodo DAG aggiorna in modo asincrono le serie storiche delle metriche per nodo senza rallentare il flusso critico e senza effettuare chiamate di rete esterne.",
            "Elementi del diagramma: Execution Scheduler & Circuit Breaker, Dashboard Telemetria e Optimization Advisor, F9 | Dimensione: M | Dipendenze: ORCH-02, ORCH-04",
            "Criteri di accettazione (Dato / Quando / Allora):",
            "1. Dato l'esecuzione di più run di un DAG con successi, retry ed errori di tool sui vari nodi, Quando l'Execution Scheduler completa ciascuno step, Allora il collettore telemetrico registra i conteggi di fallimento tool (totali e consecutivi), error rate, lunghezza output e indicatori di qualità/KLD per singolo nodo (F9).",
            "2. Dato un task appartenente a un dominio ad alta sensibilità (H.R. o Finance), Quando vengono salvate le metriche di telemetria Zero-Prompt, Allora vengono persistiti esclusivamente valori numerici aggregati (tassi di errore, lunghezze in token, KLD) e mai il contenuto testuale dei prompt o dei dati estratti."
        ]
    },
    {
        "id": "ORCH-23",
        "epic": "ORCH-E4",
        "type": "Task",
        "summary": "[ORCH-23] Calcolare in background la Drift Detection con soglie configurabili e generare i suggerimenti spiegabili dell'Optimization Advisor",
        "labels": ["orchestrazione", "progettato", "RF1.35"],
        "description": [
            "Descrizione: Implementare il job in background (F9) che analizza le serie telemetriche di ciascun nodo del DAG confrontandole con le soglie lette da variabili d'ambiente / file di configurazione (nessun valore cablato; valori di default nel file di setup: error_rate > 15%, fallimenti tool > 3 consecutivi, KLD > 0.1) e genera per l'Optimization Advisor raccomandazioni deterministiche e spiegabili (es. 'Aumenta la dimensione del modello', 'Disattiva questo tool', 'Aggiungi un nodo Gate'), corredate dalla metrica misurata e dalla soglia violata.",
            "Fatto quando (Done when): I test unitari con fixture telemetriche che simulano error_rate > 15%, > 3 fallimenti tool consecutivi o KLD > 0.1 verificano la generazione dell'allerta di drift e del suggerimento corrispondente con spiegazione numerica.",
            "Elementi del diagramma: Dashboard Telemetria e Optimization Advisor, F9 | Dimensione: M | Dipendenze: ORCH-22",
            "Criteri di accettazione (Dato / Quando / Allora):",
            "1. Dato un nodo del DAG in cui l'error rate supera la soglia configurata (default 15%), i fallimenti di un tool superano la soglia configurata (default 3 consecutivi) o la KLD supera la soglia configurata (default 0.1), Quando viene eseguito il job in background di Drift Detection (F9), Allora viene generato un alert associato al nodo con il suggerimento specifico (es. 'Disattiva questo tool' o 'Aumenta la dimensione del modello') e la spiegazione della metrica e della soglia che lo hanno innescato.",
            "2. Dato un nodo del DAG le cui metriche rientrano tutte nelle soglie configurate (error_rate <= 15%, fallimenti consecutivi <= 3, KLD <= 0.1), Quando gira il job in background (F9), Allora non viene generato alcun falso positivo o badge di allerta per quel nodo."
        ]
    },
    {
        "id": "ORCH-24",
        "epic": "ORCH-E4",
        "type": "Story",
        "summary": "[ORCH-24] Visualizzare i badge di allerta sui nodi inefficienti del Visual DAG Canvas e la Dashboard Telemetria & Optimization Advisor",
        "labels": ["orchestrazione", "progettato", "RF1.35", "RNF2.16"],
        "description": [
            "Come AIEngineer voglio vedere evidenziati direttamente sul Visual DAG Canvas i nodi inefficienti tramite badge di allerta (F9) e consultare la Dashboard Telemetria e Optimization Advisor per esaminare i grafici di error rate, fallimento tool e degradazione qualità/KLD e applicare con conferma i suggerimenti dell'Advisor.",
            "Elementi del diagramma: Dashboard Telemetria e Optimization Advisor, Visual DAG Canvas (ReactFlow: nodi modello, tool, gate, contesti), F9 | Dimensione: M | Dipendenze: ORCH-06, ORCH-23",
            "Criteri di accettazione (Dato / Quando / Allora):",
            "1. Dato uno o più alert di drift attivi sui nodi di un DAG (F9), Quando l'utente apre il Visual DAG Canvas o la Dashboard Telemetria e Optimization Advisor, Allora i nodi inefficienti mostrano il badge di allerta sul Canvas e, cliccandolo, l'utente visualizza la metrica misurata (etichettata come misura), la soglia superata e il suggerimento dell'Optimization Advisor (es. 'Aumenta la dimensione del modello', 'Disattiva questo tool').",
            "2. Dato un suggerimento mostrato dall'Optimization Advisor, Quando un utente con @require_role(\"AIEngineer\") sceglie di applicarlo al nodo dal pannello, Allora la modifica viene salvata sul DAG solo dopo la conferma esplicita dell'utente (con token CSRF valido), mentre un utente privo del ruolo AIEngineer riceve 403 Forbidden."
        ]
    }
]

epic_keys = {}
records = []
skipped = []
failed = []

print("\n[*] Processing Epics...")
for ep in EPICS:
    existing = find_by_summary(ep["summary"])
    if existing:
        k = existing["key"]
        epic_keys[ep["id"]] = k
        skipped.append({"id": ep["id"], "key": k, "reason": "Già esistente (creata nello STEP 1 Pilot)"})
        records.append({
            "backlog_id": ep["id"],
            "jira_key": k,
            "type": "Epic",
            "summary": ep["summary"],
            "parent_key": "—"
        })
        print(f"  [=] Epic {ep['id']} already exists: {k} (skipped duplicate creation)")
        continue

    payload = {
        "fields": {
            "project": {"key": PROJECT_KEY},
            "summary": ep["summary"],
            "issuetype": {"id": issue_types["Epic"]},
            "description": to_adf_paragraphs(ep["description"]),
            "labels": ep["labels"]
        }
    }
    res = requests.post(f"{JIRA_SERVER}/rest/api/3/issue", json=payload, auth=auth, headers=headers, timeout=20)
    if res.status_code == 201:
        k = res.json()["key"]
        epic_keys[ep["id"]] = k
        records.append({
            "backlog_id": ep["id"],
            "jira_key": k,
            "type": "Epic",
            "summary": ep["summary"],
            "parent_key": "—"
        })
        print(f"  [+] Created Epic {ep['id']}: {k} -> {ep['summary']}")
    else:
        failed.append({"id": ep["id"], "error": f"{res.status_code} {res.text}"})
        print(f"  [-] Failed Epic {ep['id']}: {res.status_code} {res.text}")

print("\n[*] Processing Stories and Tasks...")
for item in ITEMS:
    parent_key = epic_keys.get(item["epic"], "—")
    existing = find_by_summary(item["summary"])
    if existing:
        k = existing["key"]
        skipped.append({"id": item["id"], "key": k, "reason": "Già esistente (creata nello STEP 1 Pilot)"})
        records.append({
            "backlog_id": item["id"],
            "jira_key": k,
            "type": item["type"],
            "summary": item["summary"],
            "parent_key": parent_key
        })
        print(f"  [=] {item['type']} {item['id']} already exists: {k} (skipped duplicate creation)")
        continue

    payload = {
        "fields": {
            "project": {"key": PROJECT_KEY},
            "summary": item["summary"],
            "issuetype": {"id": issue_types[item["type"]]},
            "parent": {"key": parent_key},
            "description": to_adf_paragraphs(item["description"]),
            "labels": item["labels"]
        }
    }
    res = requests.post(f"{JIRA_SERVER}/rest/api/3/issue", json=payload, auth=auth, headers=headers, timeout=20)
    if res.status_code == 201:
        k = res.json()["key"]
        records.append({
            "backlog_id": item["id"],
            "jira_key": k,
            "type": item["type"],
            "summary": item["summary"],
            "parent_key": parent_key
        })
        print(f"  [+] Created {item['type']} {item['id']}: {k} (Parent: {parent_key})")
    else:
        failed.append({"id": item["id"], "error": f"{res.status_code} {res.text}"})
        print(f"  [-] Failed {item['type']} {item['id']}: {res.status_code} {res.text}")

out_json = os.path.join(os.path.dirname(os.path.abspath(__file__)), "epics", "HarnessLoop", "jira_records.json")
with open(out_json, "w", encoding="utf-8") as f:
    json.dump({"records": records, "skipped": skipped, "failed": failed}, f, indent=2, ensure_ascii=False)

print(f"\n[+] Done! Total records: {len(records)}, Skipped duplicates: {len(skipped)}, Failed: {len(failed)}")
