# mi-saina — Assistant IA local

**mi-saina** est un assistant IA local inspiré de Claude Code, fonctionnant entièrement en local avec [Ollama](https://ollama.com). Il dispose d'un accès complet à votre machine (**Linux** ou **Windows**) : exécution de commandes shell en temps réel, gestion de fichiers, recherche web, et mémoire sémantique des conversations.

## Fonctionnalités

- **LLM local via Ollama** — compatible avec tous les modèles (qwen3.5, magistral, deepseek-r1, gemma, phi4, etc.)
- **Shell interactif en temps réel** — PTY (pseudo-terminal) avec streaming de la sortie, prompts Y/n interactifs
- **Mémoire sémantique** — historique des sessions avec recherche cosinus
- **Gestion de modèles** — téléchargement, mise à jour, suppression depuis l'interface
- **Skills (slash-commands)** — `/sysinfo`, `/git`, `/top`, `/net` et créez les vôtres
- **Pièces jointes** — fichiers texte et images (pour modèles vision)
- **System prompt configurable** — instructions de base pour tous les modèles
- **Nommage automatique des sessions** — titre généré par le LLM
- **Import modèles LM Studio** — réutilise les GGUF déjà téléchargés

## Configuration matérielle recommandée

| Composant | Minimum | Recommandé |
|-----------|---------|------------|
| RAM | 16 GB | 32 GB |
| GPU VRAM | 6 GB | 8 GB+ |
| Stockage | 20 GB libres | 100 GB+ |
| OS | Linux (Arch, Ubuntu, Fedora) ou Windows 10/11 | EndeavourOS / Arch, ou Windows 11 |

## Installation rapide

### Windows (PowerShell)

Prérequis : **Python 3.11+**, **Node.js LTS** et **Ollama** (le script vous indique la commande `winget` si l'un manque).

```powershell
# 1. Cloner le dépôt
git clone https://github.com/raantss18/mi-saina.git
cd mi-saina

# 2. Lancer l'installation automatique (venv, dépendances, .env)
powershell -ExecutionPolicy Bypass -File .\install.ps1

# 3. Démarrer
powershell -ExecutionPolicy Bypass -File .\start.ps1
```

L'installeur Windows :
1. Vérifie Python, Node.js/npm, Git et Ollama
2. Crée le venv `.venv` et installe les dépendances Python (`pip install -r backend/requirements.txt`)
3. Installe les dépendances Node.js (`npm ci`)
4. Crée `.env` depuis `.env.example` s'il est absent
5. Télécharge `qwen3.5:4b` (sauf avec `-SkipModel`)

Options utiles :

| Commande | Effet |
|----------|-------|
| `.\install.ps1 -SkipModel` | Installation sans télécharger de modèle |
| `.\install.ps1 -Model qwen3.5:9b` | Choisir un autre modèle |
| `.\start.ps1 -BackendOnly` | Lancer uniquement l'API |
| `.\start.ps1 -BackendPort 8010 -FrontendPort 3001` | Changer les ports |

> Si PowerShell refuse d'exécuter le script : `powershell -ExecutionPolicy Bypass -File .\install.ps1`.
> Les scripts sont enregistrés en UTF-8 **avec BOM** pour rester compatibles avec Windows PowerShell 5.1.

### Linux (bash)

```bash
# 1. Cloner le dépôt
git clone https://github.com/raantss18/mi-saina.git
cd mi-saina

# 2. Lancer l'installation automatique
bash install.sh
```

L'installeur :
1. Vérifie/installe Python 3, Node.js, Git
2. Installe et configure Ollama
3. Télécharge le modèle par défaut (`qwen3.5:9b`)
4. Crée le venv Python et installe les dépendances
5. Installe les dépendances Node.js
6. Configure les services systemd (démarrage automatique au boot)

## Installation manuelle (étape par étape)

### Prérequis

```bash
# Arch / EndeavourOS
sudo pacman -S --needed python nodejs npm git curl

# Ubuntu / Debian
sudo apt install python3 python3-pip python3-venv nodejs npm git curl
```

### Ollama

```bash
curl -fsSL https://ollama.com/install.sh | sh
ollama pull qwen3.5:9b   # Modèle par défaut (~6.6GB)
```

### Backend Python

```bash
python3 -m venv ~/mi-saina-env
source ~/mi-saina-env/bin/activate
pip install fastapi uvicorn httpx "pydantic>=2" pydantic-settings python-dotenv \
    aiofiles websockets rich sqlalchemy aiosqlite numpy ollama duckduckgo-search
```

### Frontend Next.js

```bash
cd ~/mi-saina/frontend
npm install
```

### Configuration

```bash
cp .env.example .env
# Éditez .env pour choisir vos modèles
```

### Services systemd (démarrage auto)

```bash
# Créer les services
mkdir -p ~/.config/systemd/user

# Voir install.sh pour les fichiers de service complets
systemctl --user enable --now mi-saina-backend mi-saina-frontend
loginctl enable-linger $USER
```

### Démarrage manuel

```bash
bash ~/mi-saina/start.sh
```

## Installation sous Windows (détaillée)

### Prérequis

```powershell
winget install Python.Python.3.12
winget install OpenJS.NodeJS.LTS
winget install Ollama.Ollama
winget install Git.Git          # optionnel
```

### Ollama

```powershell
ollama pull qwen3.5:4b          # ~3.3 Go, adapté à 8 Go de VRAM
# ou un modèle plus costaud si la VRAM le permet :
# ollama pull qwen3.5:9b
```

Ollama démarre normalement avec Windows (icône dans la barre des tâches). Vérification :
`Invoke-RestMethod http://localhost:11434/api/tags`.

### Backend Python

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
```

Le paquet `pywinpty` (installé automatiquement sous Windows) fournit le **ConPTY** : le terminal interactif, les prompts `Read-Host` et le streaming temps réel fonctionnent comme sous Linux. Si ConPTY n'est pas disponible, mi-saina bascule automatiquement sur des pipes.

### Frontend Next.js

```powershell
cd frontend
npm ci
cd ..
```

> Le fichier `frontend/.npmrc` d'origine forçait `script-shell=bash` (Linux). Il a été renommé `frontend/.npmrc.linux` pour ne pas casser Windows. **Sous Linux**, si vous en avez besoin : `cp frontend/.npmrc.linux frontend/.npmrc`.

### Configuration

```powershell
Copy-Item .env.example .env
notepad .env    # choisir REASONING_MODEL / FAST_MODEL
```

Par défaut, `HOST=127.0.0.1` : l'API shell n'a **pas d'authentification**, elle ne doit donc pas être exposée sur le réseau.

### Démarrage manuel

```powershell
# Terminal 1 — backend
cd backend
..\.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000

# Terminal 2 — frontend
cd frontend
npm run dev
```

Ou en une commande : `powershell -ExecutionPolicy Bypass -File .\start.ps1`.

### Shell utilisé

| Réglage | Effet |
|---------|-------|
| `SHELL_EXECUTABLE=` (vide) | `pwsh.exe` (PowerShell 7) s'il est installé, sinon `powershell.exe` |
| `SHELL_EXECUTABLE=cmd.exe` | Utiliser `cmd.exe` |
| `SHELL_EXECUTABLE=C:\Program Files\PowerShell\7\pwsh.exe` | Chemin explicite |

Le prompt et les skills Windows sont sélectionnés automatiquement (`config/system_prompt_windows.txt` et `config/skills_windows/`). Les variantes Linux (`config/system_prompt.txt`, `config/skills/`) restent inchangées et sont utilisées sous Linux.

## Importer les modèles LM Studio

Si vous avez déjà téléchargé des modèles via LM Studio, vous pouvez les importer dans Ollama sans re-télécharger.

**Linux** (`~/.lmstudio/models/`) :

```bash
bash ~/mi-saina/import_lmstudio.sh
```

**Windows** (`%USERPROFILE%\.lmstudio\models`) :

```powershell
powershell -ExecutionPolicy Bypass -File .\import_lmstudio.ps1
# ou avec un dossier personnalisé :
powershell -ExecutionPolicy Bypass -File .\import_lmstudio.ps1 -Base "D:\LMStudio\models"
```

Les scripts détectent automatiquement ce qui est déjà importé et sautent les doublons.

## Utilisation

### Interface web

Ouvrez **http://localhost:3000** (Windows, `start.ps1`) ou **http://localhost:3001** (installation Linux via systemd). Le port est celui du frontend Next.js.

### Contrôles

| Bouton | Action |
|--------|--------|
| `↵` | Envoyer le message |
| `⏹` (rouge) | Arrêter la génération |
| `↺` | Relancer le dernier prompt |
| `⎘` | Copier la dernière réponse |
| `🗑` | Effacer la conversation |
| `📎` | Joindre un fichier / image |

### Skills (slash-commands)

Tapez `/` dans le champ pour voir les skills disponibles :

| Trigger | Description |
|---------|-------------|
| `/sysinfo` | Infos système (CPU, RAM, GPU, disque) |
| `/git` | Statut git du répertoire courant |
| `/top` | Processus les plus gourmands |
| `/net` | État réseau |
| `/pkg` | Mises à jour disponibles (sans installer) |
| `/update` | Mise à jour complète (`paru -Syu` sous Linux, `winget upgrade --all` sous Windows) |
| `/explain` | Explique la dernière commande |

Créez vos propres skills dans **⚙ Config → Skills**.

### Exécution de commandes

L'assistant peut exécuter des commandes directement sur votre machine. Il utilise la syntaxe `[EXEC: commande]` dans ses réponses. Les commandes sont exécutées dans un PTY (pseudo-terminal) avec streaming en temps réel.

**Exemples :**
- *"Crée un dossier projet dans mon home"*
- *"Met à jour mon système"* (lance `paru -Syu`)
- *"Montre-moi l'utilisation disque"*
- *"Clone ce dépôt git et installe ses dépendances"*

### Commandes root (sudo / pacman / paru)

mi-saina cible **EndeavourOS / Arch** : il utilise `pacman` et `paru` (jamais `apt`/`dnf`).

Quand une commande nécessite les droits root (`paru`, `sudo pacman -S`, `systemctl enable`…), l'interface ouvre une fenêtre **mot de passe sudo**. Le mot de passe n'est jamais stocké : il est injecté à la volée uniquement au moment où sudo l'affiche (`[sudo] password for …`), ce qui fonctionne aussi pour `paru` (qui escalade lui-même via sudo).

Les confirmations `[Y/n]` restent **interactives** : elles s'affichent dans le bloc terminal et vous répondez via le champ de saisie. mi-saina n'ajoute jamais `--noconfirm`, et ne lance jamais `paru`/`yay` avec `sudo` (ces outils refusent de tourner en root).

### Spécificités Windows

- **Pas de `sudo`** : les commandes qui nécessiteraient root sous Linux (`pacman`, `systemctl`…) ne déclenchent pas de demande de mot de passe. Les opérations qui exigent l'élévation ouvrent une fenêtre **UAC** (ex. `winget install`).
- **Gestionnaire de paquets** : `winget` (jamais `pacman`, `apt`, `snap`).
- **Shell** : PowerShell (7 `pwsh` ou 5.1 `powershell.exe`). Ni `&&` ni `||` en 5.1 : les commandes enchaînent avec `;`.
- **Ouverture graphique** : `Start-Process -FilePath "C:\chemin\fichier"` ou `explorer "C:\chemin\dossier"`.
- **Sécurité** : les motifs destructifs Windows sont bloqués (`format C:`, `diskpart`, `Remove-Item -Recurse -Force C:\`, `bcdedit`, `vssadmin delete`, arrêt/redémarrage…).

## Structure du projet

```
mi-saina/
├── backend/                 # API FastAPI
│   ├── main.py
│   ├── config.py
│   ├── routers/
│   │   ├── chat.py          # WebSocket + shell streaming
│   │   ├── models.py        # Gestion modèles Ollama
│   │   ├── shell.py         # Exécution shell
│   │   ├── search.py        # Recherche DuckDuckGo
│   │   ├── memory.py        # Sessions et mémoire
│   │   └── config_router.py # System prompt + skills
│   └── services/
│       ├── llm.py           # Interface Ollama
│       ├── app_paths.py     # Prompt/skills selon la plateforme
│       ├── shell_stream.py  # PTY streaming (façade + POSIX)
│       ├── shell_stream_win.py # ConPTY Windows + repli pipes
│       ├── shell_exec.py    # Exécution simple
│       ├── web_search.py    # DuckDuckGo
│       └── memory.py        # SQLite + embeddings
├── frontend/                # Next.js
│   ├── app/
│   │   ├── page.tsx         # Interface principale
│   │   └── layout.tsx
│   ├── lib/
│   │   └── api.ts           # URL backend centralisées (API_URL / WS_URL)
│   └── components/
│       ├── ChatWindow.tsx
│       ├── MemoryPanel.tsx
│       ├── ModelPanel.tsx
│       ├── ConfigPanel.tsx
│       └── SearchResults.tsx
├── config/
│   ├── system_prompt.txt    # Instructions globales (Linux)
│   ├── system_prompt_windows.txt # Instructions globales (Windows)
│   ├── skills/              # Skills Linux
│   └── skills_windows/      # Skills Windows (PowerShell)
├── .env.example
├── install.sh               # Installation Linux
├── start.sh                 # Démarrage Linux
├── install.ps1              # Installation Windows
├── start.ps1                # Démarrage Windows
├── import_lmstudio.sh       # Import GGUF LM Studio (Linux)
└── import_lmstudio.ps1      # Import GGUF LM Studio (Windows)
```

## Configuration avancée

### Changer le modèle

Via l'interface : bouton **⬡ Modèles** dans le header.

Via le fichier `.env` :
```bash
REASONING_MODEL=magistral:small
FAST_MODEL=magistral:small
```

### Changer les ports / l'URL du backend

Le backend écoute sur `HOST`/`PORT` (`.env`). Le frontend utilise par défaut `http://127.0.0.1:8000` (voir `frontend/lib/api.ts`). Pour un autre port, créez `frontend/.env.local` à partir de `frontend/.env.local.example` :

```bash
NEXT_PUBLIC_API_URL=http://127.0.0.1:8010
NEXT_PUBLIC_WS_URL=ws://127.0.0.1:8010/chat/ws
```

`start.ps1` positionne ces variables automatiquement lorsque vous utilisez `-BackendPort`.

### Modifier le system prompt

Via l'interface : **⚙ Config → System Prompt**.

Ou directement dans le fichier :
- Linux : `config/system_prompt.txt`
- Windows : `config/system_prompt_windows.txt`

Sous Windows, les skills se trouvent dans `config/skills_windows/`.

### Ajouter un modèle personnalisé

```bash
# Depuis Ollama Hub
ollama pull nom-du-modele

# Depuis un fichier GGUF local
echo "FROM /chemin/vers/model.gguf" | ollama create mon-modele -f /dev/stdin
```

## Dépannage

### Le backend ne démarre pas

**Linux (systemd)** :
```bash
systemctl --user status mi-saina-backend
journalctl --user -u mi-saina-backend -n 50
```

**Windows** :
```powershell
# Vérifier que le port est libre
Get-NetTCPConnection -LocalPort 8000 -State Listen
# Relancer en avant-plan pour voir l'erreur
cd backend
..\.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000
```

### Le port est déjà utilisé (Windows)

```powershell
# Voir le processus qui écoute sur le port, puis le terminer
Get-NetTCPConnection -LocalPort 8000 -State Listen | Select-Object OwningProcess
taskkill /PID <PID> /T /F
# ou lancer sur un autre port
powershell -ExecutionPolicy Bypass -File .\start.ps1 -BackendPort 8010
```

### Ollama ne répond pas

```bash
# Linux
curl http://localhost:11434/api/tags   # Vérifier l'API
pgrep -a ollama                         # Vérifier le processus
systemctl --user restart ollama         # Redémarrer
```

```powershell
# Windows
Invoke-RestMethod http://localhost:11434/api/tags
Get-Process ollama -ErrorAction SilentlyContinue
# Relancer si absent :
ollama serve
```

### Le terminal interactif ne fonctionne pas (Windows)

mi-saina utilise **ConPTY** via `pywinpty`, avec repli automatique sur des pipes. ConPTY requiert Windows 10 (1809+) ou Windows 11. Vérifiez l'installation :

```powershell
.\.venv\Scripts\python.exe -c "import winpty; print(winpty.__version__)"
```

### Déplacer le projet hors d'un lecteur compressé

Éviter de faire tourner mi-saina depuis un lecteur réseau ou compressé (ex. lecteur `Y:` de type « School ») : les performances de `node_modules`, du venv et de SQLite peuvent s'effondrer. Préférez `C:\dev\miSaina`.

### Mise à jour de l'application

```bash
cd mi-saina
git pull
bash install.sh   # Linux — ré-exécuter pour mettre à jour les dépendances
```

```powershell
cd mi-saina
git pull
powershell -ExecutionPolicy Bypass -File .\install.ps1 -SkipModel   # Windows
```

### Les commandes shell ne s'exécutent pas

Vérifiez que le backend tourne et que votre modèle comprend la syntaxe `[EXEC: ...]`. Le system prompt inclut les instructions nécessaires.

## Licence

MIT — Libre d'utilisation, modification et distribution.
