import csv
import os
from pathlib import Path
from dotenv import load_dotenv
from google import genai
from pypdf import PdfReader
from playwright.sync_api import sync_playwright

# ================= CONFIGURAÇÕES =================
BASE_DIR = Path(__file__).parent
load_dotenv(BASE_DIR / ".env")

CHROME_PROFILE_DIR = str(BASE_DIR / "chrome_profile")
CV_PDF_PATH = BASE_DIR / "Currículo Cícero da Silva Bezerra.pdf"
LINKEDIN_CSV_PATH = BASE_DIR / "Profile.csv"

# --- INICIO PARAMETRIZACAO CONFIG_CRM.JSON ---
def _carregar_linkedin_url_config(padrao):
    import json as _json
    from pathlib import Path as _Path
    _cfg = _Path(__file__).resolve().parent / "config_crm.json"
    if _cfg.exists():
        try:
            _data = _json.loads(_cfg.read_text(encoding="utf-8"))
            _url = (_data.get("meu_linkedin_url") or "").strip()
            if _url:
                return _url
        except Exception:
            pass
    return padrao
# --- FIM PARAMETRIZACAO CONFIG_CRM.JSON ---

MEU_LINKEDIN_URL = "https://www.linkedin.com/in/cicero-da-silva-bezerra/"
MEU_LINKEDIN_URL = _carregar_linkedin_url_config(MEU_LINKEDIN_URL)

SAIDA_PERFIL = BASE_DIR / "perfil_consolidado.txt"

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
client = genai.Client(api_key=GEMINI_API_KEY) if GEMINI_API_KEY else None
# =================================================


def ler_cv_pdf() -> str:
    if not CV_PDF_PATH.exists():
        print("[INFO] curriculo.pdf não encontrado (pulando).")
        return ""
    reader = PdfReader(str(CV_PDF_PATH))
    texto = "\n".join(page.extract_text() or "" for page in reader.pages)
    print("[OK] Currículo PDF lido com sucesso.")
    return texto.strip()


def ler_profile_csv() -> str:
    if not LINKEDIN_CSV_PATH.exists():
        print("[INFO] Profile.csv não encontrado (pulando).")
        return ""
    linhas = []
    with open(LINKEDIN_CSV_PATH, mode="r", encoding="utf-8", errors="ignore") as f:
        leitor = csv.DictReader(f)
        for row in leitor:
            linhas.append(" | ".join(f"{k}: {v}" for k, v in row.items() if v))
    print("[OK] Profile.csv do LinkedIn lido com sucesso.")
    return "\n".join(linhas).strip()


def ler_perfil_url(url: str) -> str:
    if not url:
        return ""
    url_base = url.rstrip("/") + "/"
    print(f"--> Lendo seções detalhadas do LinkedIn: {url_base}")

    blocos_url = []
    secoes = [
        ("EXPERIÊNCIAS COMPLETAS (INCLUINDO ANTERIORES)", f"{url_base}details/experience/"),
        ("LICENÇAS, TREINAMENTOS E CERTIFICADOS", f"{url_base}details/certifications/"),
        ("COMPETÊNCIAS (SKILLS)", f"{url_base}details/skills/"),
    ]

    with sync_playwright() as p:
        browser = p.chromium.launch_persistent_context(
            user_data_dir=CHROME_PROFILE_DIR,
            headless=False,
            slow_mo=100
        )
        page = browser.pages[0]
        page.goto(url_base, wait_until="domcontentloaded", timeout=60000)

        print("\n[PAUSA] Confira se você está logado e vendo o seu perfil.")
        input(">>> Pressione ENTER aqui no terminal para iniciar a extração... ")

        for titulo, link in secoes:
            try:
                print(f"--> Extraindo {titulo}...")
                page.goto(link, wait_until="domcontentloaded", timeout=60000)
                page.wait_for_timeout(3000)

                # Rola a página para carregar itens sob demanda
                for _ in range(6):
                    page.mouse.wheel(0, 1000)
                    page.wait_for_timeout(700)

                if page.locator("main section").count() > 0:
                    texto = page.locator("main section").first.inner_text()
                else:
                    texto = page.locator("main").inner_text()

                blocos_url.append(f"--- {titulo} ---\n{texto.strip()}")
            except Exception as e:
                print(f"[AVISO] Não foi possível ler {titulo}: {e}")

        browser.close()

    print("[OK] Seções detalhadas do LinkedIn coletadas com sucesso.")
    return "\n\n".join(blocos_url)[:14000].strip()


def gerar_guia_de_busca_com_ia(texto_consolidado: str) -> str:
    if not client:
        print("[AVISO] GEMINI_API_KEY não configurada. Pulando geração do resumo estratégico.")
        return ""

    print("--> Gerando Resumo Estratégico de Busca com Gemini...")
    prompt = f"""
    Você é um especialista em recrutamento executivo de TI e LinkedIn.
    Analise as 3 fontes do perfil abaixo e gere um bloco estruturado e objetivo contendo APENAS
    as informações primordiais para um robô de CRM buscar VAGAS, EMPRESAS e CONTATOS:

    1. CARGOS-ALVO PARA VAGAS (lista de 6 a 10 títulos exatos)
    2. SEGMENTOS E TIPOS DE EMPRESAS-ALVO (com foco em aderência ao histórico real)
    3. PALAVRAS-CHAVE TÉCNICAS, DE GESTÃO E CERTIFICAÇÕES (as mais fortes para filtros)
    4. PERFIS DE CONTATOS/DECISORES PARA NETWORKING (ex.: cargos de recrutadores e gestores diretos)
    5. DIFERENCIAIS DE ABORDAGEM (3 pontos curtos e fortes para mensagens de conexão)
    6. EXPERIÊNCIAS ANTERIORES E TREINAMENTOS RELEVANTES (resuma o que veio do LinkedIn e não estava no CV)

    PERFIL COMPLETO:
    {texto_consolidado[:18000]}
    """
    try:
        resposta = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=prompt,
        )
        print("[OK] Resumo Estratégico gerado com sucesso pela IA.")
        return f"=== RESUMO ESTRATÉGICO PARA BUSCA (GERADO PELA IA) ===\n{resposta.text.strip()}"
    except Exception as e:
        print(f"[AVISO] Falha ao gerar resumo com IA: {e}")
        return ""


def consolidar_perfil():
    blocos = []

    cv = ler_cv_pdf()
    if cv:
        blocos.append(f"=== FONTE 1: CURRÍCULO (PDF) ===\n{cv}")

    csv_dados = ler_profile_csv()
    if csv_dados:
        blocos.append(f"=== FONTE 2: EXPORTAÇÃO LINKEDIN (CSV) ===\n{csv_dados}")

    url_dados = ler_perfil_url(MEU_LINKEDIN_URL)
    if url_dados:
        blocos.append(f"=== FONTE 3: DETALHES DO LINKEDIN (URL) ===\n{url_dados}")

    if not blocos:
        print("[AVISO] Nenhuma fonte encontrada.")
        return

    conteudo_bruto = "\n\n".join(blocos)
    resumo_ia = gerar_guia_de_busca_com_ia(conteudo_bruto)

    if resumo_ia:
        conteudo_final = f"{resumo_ia}\n\n{conteudo_bruto}"
    else:
        conteudo_final = conteudo_bruto

    SAIDA_PERFIL.write_text(conteudo_final, encoding="utf-8")
    print(f"\n[SUCESSO] Perfil consolidado salvo em: {SAIDA_PERFIL.name}")


if __name__ == "__main__":
    consolidar_perfil()