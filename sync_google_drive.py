"""
=============================================================================
SINCRONIZADOR GOOGLE DRIVE API • BOLETINS DA QUALIDADE DO AR (SANTARÉM)
Upload automático e autônomo na nuvem via Google Drive API v3
Suporta autenticação via OAuth 2.0 (token.json) ou Service Account
=============================================================================
"""

import os
import sys
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CREDENTIALS_FILE = os.path.join(BASE_DIR, "credentials.json")
TOKEN_FILE = os.path.join(BASE_DIR, "token.json")
SERVICE_ACCOUNT_FILE = os.path.join(BASE_DIR, "service_account.json")

# Escopo para upload e gerenciamento de arquivos criados pelo app
SCOPES = ["https://www.googleapis.com/auth/drive.file"]

# ID da pasta de destino no Google Drive (opcional, se não definir vai para a raiz)
DRIVE_FOLDER_ID = os.getenv("GOOGLE_DRIVE_FOLDER_ID", "").strip()

def obter_servico_drive():
    """Autentica e retorna a instância do serviço Google Drive v3."""
    creds = None

    # 1. Tentativa via Service Account (sem interação com usuário)
    if os.path.exists(SERVICE_ACCOUNT_FILE):
        try:
            from google.oauth2 import service_account
            creds = service_account.Credentials.from_service_account_file(
                SERVICE_ACCOUNT_FILE, scopes=SCOPES
            )
            return build("drive", "v3", credentials=creds)
        except Exception as e:
            print(f"[DRIVE API] Erro ao carregar service_account.json: {e}")

    # 2. Tentativa via OAuth 2.0 (token.json salvo)
    if os.path.exists(TOKEN_FILE):
        try:
            creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)
        except Exception:
            creds = None

    # Se não há credenciais válidas, renova ou inicia novo fluxo
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
                with open(TOKEN_FILE, "w", encoding="utf-8") as f:
                    f.write(creds.to_json())
            except Exception as e:
                print(f"[DRIVE API] Erro ao renovar token.json: {e}")
                creds = None

        if not creds:
            if not os.path.exists(CREDENTIALS_FILE):
                print(f"[DRIVE API] Arquivo credentials.json não encontrado em {BASE_DIR}", flush=True)
                return None
            flow = InstalledAppFlow.from_client_secrets_file(CREDENTIALS_FILE, SCOPES)
            print("[DRIVE API] Abrindo navegador para autorização...", flush=True)
            creds = flow.run_local_server(
                host="localhost",
                port=8088,
                authorization_prompt_message="Acesse o link a seguir para autorizar o acesso:\n{url}",
                success_message="Autenticação concluída com sucesso! Pode fechar esta janela.",
                open_browser=True
            )
            with open(TOKEN_FILE, "w", encoding="utf-8") as f:
                f.write(creds.to_json())
            print(f"[DRIVE API] Autenticação realizada com sucesso! Token salvo em {TOKEN_FILE}", flush=True)

    return build("drive", "v3", credentials=creds)

def upload_arquivo(caminho_local: str, folder_id: str = None) -> str:
    """Faz upload de um arquivo para o Google Drive. Atualiza se já existir."""
    if not os.path.exists(caminho_local):
        print(f"[DRIVE API] Arquivo local não encontrado: {caminho_local}")
        return None

    service = obter_servico_drive()
    if not service:
        # Modo silencioso se o usuário ainda não colocou as credenciais
        return None

    alvo_folder = folder_id or DRIVE_FOLDER_ID or None
    nome_arquivo = os.path.basename(caminho_local)

    # 1. Verifica se já existe um arquivo com esse mesmo nome na pasta
    query = f"name = '{nome_arquivo}' and trashed = false"
    if alvo_folder:
        query += f" and '{alvo_folder}' in parents"

    try:
        response = service.files().list(
            q=query,
            spaces="drive",
            fields="files(id, name)"
        ).execute()

        arquivos_existentes = response.get("files", [])
        media = MediaFileUpload(caminho_local, resumable=True)

        if arquivos_existentes:
            file_id = arquivos_existentes[0]["id"]
            # Atualiza o arquivo existente
            updated_file = service.files().update(
                fileId=file_id,
                media_body=media
            ).execute()
            print(f"[DRIVE API] Arquivo atualizado no Drive: {nome_arquivo} (ID: {file_id})")
            return file_id
        else:
            # Cria novo arquivo
            file_metadata = {"name": nome_arquivo}
            if alvo_folder:
                file_metadata["parents"] = [alvo_folder]

            new_file = service.files().create(
                body=file_metadata,
                media_body=media,
                fields="id"
            ).execute()
            file_id = new_file.get("id")
            print(f"[DRIVE API] Upload concluído no Drive: {nome_arquivo} (ID: {file_id})")
            return file_id
    except Exception as e:
        print(f"[DRIVE API] Erro ao enviar '{nome_arquivo}' para o Drive: {e}")
        return None

def sincronizar_pasta_saida():
    """Envia todos os boletins gerados na pasta saida para o Google Drive."""
    saida_dir = os.path.join(BASE_DIR, "saida")
    if not os.path.exists(saida_dir):
        print("[DRIVE API] Pasta 'saida' não existe.")
        return

    arquivos = [f for f in os.listdir(saida_dir) if f.startswith("boletim") and f.endswith((".png", ".jpeg", ".jpg"))]
    print(f"\n[DRIVE API] Sincronizando {len(arquivos)} boletins com o Google Drive...")

    sucesso = 0
    for arq in sorted(arquivos):
        caminho = os.path.join(saida_dir, arq)
        fid = upload_arquivo(caminho)
        if fid:
            sucesso += 1

    print(f"[DRIVE API] Sincronização finalizada: {sucesso}/{len(arquivos)} enviados com sucesso.\n")

if __name__ == "__main__":
    if "--auth" in sys.argv:
        print("[DRIVE API] Iniciando fluxo de autenticação...")
        s = obter_servico_drive()
        if s:
            print("[DRIVE API] Sucesso! Conexão com Google Drive estabelecida.")
        else:
            print("[DRIVE API] Arquivo credentials.json não encontrado em", BASE_DIR)
    else:
        sincronizar_pasta_saida()
