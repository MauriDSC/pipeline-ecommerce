"""
scraper_ml.py
=============

Rastreador de precos de e-commerce com foco no Mercado Livre.

Realiza a extracao de nome e preco de um produto a partir de uma URL
utilizando um navegador real (Chromium headless) controlado pelo
Playwright, contornando bloqueios de geolocalizacao e anti-bot baseados
em fingerprinting de requisicoes simples (requests).

Em seguida registra o resultado em um historico CSV (com append
inteligente) seguindo a mesma arquitetura ETL da versao anterior.

Bibliotecas utilizadas:
    - playwright (async_api)  -> navegador real headless
    - pandas                  -> estruturacao dos dados
    - datetime                -> registro de data/hora
"""

# Imports da biblioteca padrao
import asyncio
import os
from datetime import datetime

# Imports de bibliotecas de terceiros
import pandas as pd
from playwright.async_api import async_playwright


# Caminho do arquivo de historico (constante para facil manutencao)
ARQUIVO_HISTORICO = "historico_precos.csv"

# URL de exemplo (Books to Scrape)
URL_EXEMPLO = "https://books.toscrape.com/catalogue/a-light-in-the-attic_1000/index.html"



async def raspar_produto_mercado_livre(url: str) -> dict:
    """
    Abre a URL em um navegador Chromium headless controlado pelo
    Playwright e extrai o nome e o preco do produto.

    O ML entrega uma pagina HTML completa de produto quando o request
    vem de um navegador real com JS habilitado. Usamos locators
    modernos do Playwright com try/except para cada campo - se o
    seletor nao existir, retornamos 'Elemento nao encontrado' em vez
    de quebrar a execucao.

    Args:
        url (str): Endereco (URL) da pagina de produto no Mercado Livre.

    Returns:
        dict: Dicionario com as chaves 'Data_Hora', 'Produto', 'Preco'
              e 'URL'. Em caso de falha, os campos permanecem preenchidos
              com valores padrao e 'Produto'/'Preco' podem conter um aviso.
    """
    # ----- 1. Inicializacao do navegador (async context manager) -----
    # async_playwright garante que o driver sera encerrado corretamente
    # mesmo se ocorrer uma excecao durante a extracao.
    async with async_playwright() as p:
        # headless=True: sem interface grafica (mais rapido e leve)
        browser = await p.chromium.launch(headless=True)

        # Criamos um contexto com user-agent de Chrome real e locale
        # pt-BR para reduzir chance de cair na landing de geolocalizacao.
        context = await browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
            locale="pt-BR",
            viewport={"width": 1366, "height": 768},
        )
        page = await context.new_page()

        # ----- 2. Navegacao ate a URL do produto -----
        # wait_until='domcontentloaded' garante que o DOM basico esta
        # pronto antes de extrair, sem precisar esperar todos os assets.
        try:
            await page.goto(url, wait_until="domcontentloaded", timeout=30000)
            # Espera adicional leve para o JS do ML hidratar a pagina.
            # Se a pagina redirecionar para account-verification, isso
            # nao ajuda (CAPTCHA requer interacao humana), mas nao
            # atrasa muito em caso de sucesso.
            try:
                await page.wait_for_load_state(
                    "networkidle", timeout=8000
                )
            except Exception:
                # networkidle pode estourar se houver analytics/ads
                # carregando continuamente - nao eh fatal.
                pass
        except Exception as erro:
            print(f"[ERRO] Falha ao acessar a URL: {erro}")
            await browser.close()
            return {
                "Data_Hora": datetime.now().strftime("%Y-%m-%d %H:%M"),
                "Produto": "Elemento nao encontrado",
                "Preco": "Elemento nao encontrado",
                "URL": url,
            }

        # ----- 2.1. Deteccao de bloqueio anti-bot -----
        # O Mercado Livre pode nos redirecionar para a landing de
        # verificacao de conta. Nesse caso, todos os locators vao
        # falhar e precisamos avisar o usuario com clareza.
        url_final = page.url
        if "account-verification" in url_final or "suspicious-traffic" in url_final:
            print(
                "[AVISO] O Mercado Livre redirecionou para a pagina de "
                "verificacao anti-bot. O conteudo do produto NAO foi "
                "entregue (requer interacao humana / CAPTCHA). "
                "Locators retornarao fallback."
            )

        # ----- 3. Extracao do NOME do produto -----
        # Tenta varios locators em ordem de preferencia. Cada try/except
        # isolado garante que uma falha em um seletor nao quebre os
        # proximos.
        nome_produto = "Elemento nao encontrado"

        # 3.1) Meta tag og:title (a mais confiavel)
        try:
            meta_og = page.locator('meta[property="og:title"]')
            await meta_og.wait_for(state="attached", timeout=5000)
            conteudo = await meta_og.get_attribute("content")
            if conteudo and conteudo.strip():
                nome_produto = conteudo.strip()
        except Exception as erro:
            print(f"[AVISO] og:title nao encontrado: {erro}")

        # 3.2) Tag <h1> com classe ui-pdp-title (layout tradicional)
        if nome_produto == "Elemento nao encontrado":
            try:
                h1 = page.locator("h1.ui-pdp-title")
                await h1.wait_for(state="attached", timeout=5000)
                texto = await h1.inner_text()
                if texto and texto.strip():
                    nome_produto = texto.strip()
            except Exception as erro:
                print(f"[AVISO] h1.ui-pdp-title nao encontrado: {erro}")

        # 3.3) Qualquer <h1> como ultimo recurso
        if nome_produto == "Elemento nao encontrado":
            try:
                h1_generico = page.locator("h1").first
                await h1_generico.wait_for(state="attached", timeout=5000)
                texto = await h1_generico.inner_text()
                if texto and texto.strip():
                    nome_produto = texto.strip()
            except Exception as erro:
                print(f"[AVISO] h1 generico nao encontrado: {erro}")

        # ----- 4. Extracao do PRECO do produto -----
        # O ML normalmente expoe o preco em duas tags: fracao (reais)
        # e centavos. Tambem aceitamos a meta og:price como fallback.
        preco_produto = "Elemento nao encontrado"

        # 4.1) og:price (meta tag) - formato padrao de e-commerce
        try:
            meta_preco = page.locator('meta[property="og:price"]')
            await meta_preco.wait_for(state="attached", timeout=5000)
            conteudo = await meta_preco.get_attribute("content")
            if conteudo and conteudo.strip():
                preco_produto = f"R$ {conteudo.strip()}"
        except Exception as erro:
            print(f"[AVISO] og:price nao encontrado: {erro}")

        # 4.2) Fracao + centavos do layout tradicional do ML
        if preco_produto == "Elemento nao encontrado":
            try:
                fracao_locator = page.locator(
                    "p.price_color"
                ).first
                await fracao_locator.wait_for(state="attached", timeout=5000)
                fracao = (await fracao_locator.inner_text()).strip()

                centavos_locator = page.locator(
                    "span.andes-money-amount__cents"
                ).first
                try:
                    await centavos_locator.wait_for(
                        state="attached", timeout=2000
                    )
                    centavos = (await centavos_locator.inner_text()).strip()
                except Exception:
                    centavos = "00"

                centavos = centavos.zfill(2)
                if fracao:
                    preco_produto = f"R$ {fracao},{centavos}"
            except Exception as erro:
                print(f"[AVISO] tags de preco do ML nao encontradas: {erro}")

        # 4.3) Meta itemprop="price" (Schema.org microdata)
        if preco_produto == "Elemento nao encontrado":
            try:
                meta_itemprop = page.locator('meta[itemprop="price"]')
                await meta_itemprop.wait_for(state="attached", timeout=5000)
                conteudo = await meta_itemprop.get_attribute("content")
                if conteudo and conteudo.strip():
                    preco_produto = f"R$ {conteudo.strip()}"
            except Exception as erro:
                print(f"[AVISO] itemprop=price nao encontrado: {erro}")

        # ----- 5. Encerramento do navegador -----
        await browser.close()

    # ----- 6. Montagem do dicionario de retorno -----
    return {
        "Data_Hora": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "Produto": nome_produto,
        "Preco": preco_produto,
        "URL": url,
    }


def salvar_no_historico(registro: dict) -> None:
    """
    Persiste o registro no CSV de historico, criando o arquivo com
    cabecalho caso ainda nao exista, ou apenas adicionando uma nova
    linha (append) caso o arquivo ja esteja presente.

    Args:
        registro (dict): Dicionario com as chaves 'Data_Hora', 'Produto',
                         'Preco' e 'URL'.
    """
    # Converte o dicionario em um DataFrame de uma unica linha
    df_linha = pd.DataFrame([registro])

    # Verifica se o arquivo ja existe para decidir entre criar ou anexar
    arquivo_existe = os.path.isfile(ARQUIVO_HISTORICO)

    if not arquivo_existe:
        # Primeira execucao: cria o arquivo escrevendo o cabecalho
        df_linha.to_csv(ARQUIVO_HISTORICO, index=False, encoding="utf-8-sig")
        print(f"[OK] Arquivo criado em: {ARQUIVO_HISTORICO}")
    else:
        # Execucoes subsequentes: anexa sem repetir o cabecalho
        df_linha.to_csv(
            ARQUIVO_HISTORICO,
            mode="a",            # modo append
            header=False,        # nao repete o cabecalho
            index=False,
            encoding="utf-8-sig",
        )
        print(f"[OK] Linha anexada ao historico: {ARQUIVO_HISTORICO}")


# =============================================================
# Ponto de entrada do script
# =============================================================
if __name__ == "__main__":
    # 1) Executa a extracao (async)
    print("[INFO] Iniciando extracao do produto (Playwright headless)...")
    registro = asyncio.run(raspar_produto_mercado_livre(URL_EXEMPLO))

    # 2) Exibe o resultado no console
    print("\n--- DADOS COLETADOS ---")
    for chave, valor in registro.items():
        print(f"{chave}: {valor}")

    # 3) Persiste no CSV de historico
    salvar_no_historico(registro)
