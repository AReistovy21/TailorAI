# Cloud providers: copy (EN / IT)

Frames: `machines-providers-list.png`, `-connect.png`, `-instances.png`, `-modal.png`. File: `view/TailorAI-providers.figcraft` (frames "TailorAI - Machines (cloud providers: ...)").

| Key | EN | IT |
|---|---|---|
| section title | Cloud providers | Provider cloud |
| section hint (list) | Rent GPU from a provider you connect with your own key. The provider bills you, not TailorAI. | Noleggia GPU da un provider che colleghi con la tua chiave. Ti fattura il provider, non TailorAI. |
| section hint (connect) | Connect a provider with your own API key. | Collega un provider con la tua chiave API. |
| section hint (instances) | Manage connected providers and control GPU instances. | Gestisci i provider collegati e controlla le istanze GPU. |
| RunPod subtitle | Pods · start and stop | Pod · avvio e arresto |
| Vast.ai subtitle | GPU marketplace · start and stop | Marketplace GPU · avvio e arresto |
| Modal subtitle | Sandboxes · no stop and start | Sandbox · niente stop e start |
| RunPod text | Start and stop your own GPU pods. Billed per hour by RunPod. | Avvia e ferma i tuoi pod GPU. Fatturati a ore da RunPod. |
| Vast.ai text | Rent a GPU instance and stop it when finished. Billed by Vast.ai. | Noleggia un'istanza GPU e fermala a lavoro finito. Fatturata da Vast.ai. |
| Modal text | Run code in a Sandbox. A Sandbox ends when its work finishes. | Esegui codice in una Sandbox. Una Sandbox finisce quando ha finito il lavoro. |
| status Connected | Connected | Collegato |
| status Not connected | Not connected | Non collegato |
| button Manage | Manage | Gestisci |
| button Connect | Connect | Collega |
| form title | Connect {provider} | Collega {provider} |
| Modal form hint | Modal needs two keys. Create them in your Modal settings. | Modal richiede due chiavi. Creale nelle impostazioni di Modal. |
| RunPod form hint | Create a key with read and write access in your RunPod settings. | Crea una chiave con accesso in lettura e scrittura nelle impostazioni di RunPod. |
| field API key | API key | Chiave API |
| field Token ID | Token ID | ID token |
| field Token secret | Token secret | Segreto del token |
| encryption note | Stored encrypted on the server. After saving, the keys are never shown again. | Salvate cifrate sul server. Dopo il salvataggio le chiavi non si vedono più. |
| button Save / Cancel | Save / Cancel | Salva / Annulla |
| link RunPod | Create a key at runpod.io/console/user/settings | Crea una chiave su runpod.io/console/user/settings |
| link Modal | Create tokens at modal.com/settings/tokens | Crea i token su modal.com/settings/tokens |
| error banner (422 `invalid_provider_credentials`) | The provider did not accept these keys | Il provider non ha accettato queste chiavi |
| instances summary | 4 instances · Start and stop supported | 4 istanze · Avvio e arresto supportati |
| Modal summary | 2 sandboxes · Ephemeral execution | 2 sandbox · Esecuzione temporanea |
| buttons | Refresh / Replace keys / Disconnect | Aggiorna / Sostituisci chiavi / Scollega |
| cost notice title | Starting an instance is billed by the provider. | L'avvio di un'istanza è fatturato dal provider. |
| cost notice text | Hourly rates accrue on your RunPod account while an instance is running. Stop an instance when you finish to end the GPU billing. | Le tariffe orarie maturano sul tuo account RunPod finché l'istanza è in esecuzione. Fermala a lavoro finito per chiudere la fatturazione GPU. |
| table headers | Name · GPU · VRAM · Status · Cost / hr · Actions | Nome · GPU · VRAM · Stato · Costo / ora · Azioni |
| status pills | running · stopped · starting · error | in esecuzione · fermo · in avvio · errore |
| buttons Start / Stop | Start / Stop | Avvia / Ferma |
| VRAM note | VRAM is shown as a dash when the provider does not report it. | La VRAM è un trattino quando il provider non la comunica. |
| Modal notice title | A Sandbox cannot be started again | Una Sandbox non si può riavviare |
| Modal notice text | It ends when its work finishes. End sandbox stops it now for good and cannot be undone. | Finisce quando ha finito il lavoro. "Termina sandbox" la chiude subito per sempre, senza annullamento. |
| button End sandbox | End sandbox | Termina sandbox |
| dialog title | End this Sandbox? | Terminare questa Sandbox? |
| dialog text | This ends the Sandbox and cannot be undone. | Questo termina la Sandbox e non si può annullare. |
