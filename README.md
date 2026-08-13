# 🛒 Pipeline de Mineração de Dados de E-commerce (Web Scraping ETL)

## 📌 Visão Geral e Resolução do Problema
Este projeto é um pipeline ETL automatizado desenvolvido para rastrear, extrair e armazenar históricos de preços de produtos em sites de e-commerce. O desafio principal resolvido por este script é a **superação de defesas anti-bot agressivas** (como CAPTCHAs, bloqueios de IP e micro-landings de geolocalização) utilizando navegação fantasma avançada.

O foco da aplicação é a **mineração de dados contínua**, coletando informações de mercado estruturadas para análises de competitividade ou alertas de oportunidade.

## ⚙️ Arquitetura Técnica
O projeto foi construído seguindo uma arquitetura de extração resiliente:
1. **Extração (Extract):** Utilização de *Headless Browsers* assíncronos para renderizar o JavaScript completo da página, simulando uma interação humana legítima e evitando falsos-positivos de bloqueios de segurança.
2. **Transformação (Transform):** Limpeza e padronização dos dados não estruturados do HTML (DOM Parsing) implementando estratégias de *Fallback* (múltiplas tentativas de localização de seletores CSS).
3. **Carga (Load):** Persistência inteligente usando bibliotecas de análise de dados. O script anexa novos registros (Append) preservando a integridade do banco de dados relacional anterior sem sobrescrever informações.

## 🛠️ Tecnologias Utilizadas
* **Python 3.x:** Linguagem principal do pipeline.
* **Playwright:** Motor de automação para renderização de DOM complexo e bypass de segurança.
* **Pandas:** Estruturação, limpeza e persistência do DataFrame.
* **BeautifulSoup4 / Requests:** Mecanismos secundários de extração e fallback de sintaxe.

## 🚀 Guia Prático de Execução

Siga as instruções abaixo para replicar o ambiente e executar o rastreador na sua máquina local.

**1. Clone o repositório**
```bash
git clone [https://github.com/SEU_USUARIO/SEU_REPOSITORIO.git](https://github.com/SEU_USUARIO/SEU_REPOSITORIO.git)
cd SEU_REPOSITORIO