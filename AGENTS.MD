# Projeto: caçador de ofertas (piloto pessoal)

## Objetivo
Ler grupos de promoção do Telegram dos quais participo e me avisar
quando um item (eletrônicos e eletrodomésticos) estiver com bom preço.

## Stack
Python 3.12, Telethon, SQLite, pytest, PyYAML

## Arquitetura
- fontes/    cada fonte devolve ofertas no formato: titulo, preco, link, origem
- filtro.py  catálogo, categorias e regras de preço
- banco.py   SQLite (ofertas e histórico de preços)
- alerta.py  envio pelo meu bot do Telegram
- links.py   função montar_link(oferta), hoje devolve o link original
- catalogo.yaml e categorias.yaml  (minha configuração)

## Regras
- Mudanças pequenas, uma por vez, sempre com teste
- Explicar o plano e esperar minha aprovação antes de editar arquivos
- Não instalar pacotes nem rodar comandos sem eu aprovar
- Telegram: SOMENTE LEITURA. Nunca enviar mensagens pela minha conta
- Segredos (api_id, api_hash, token, sessão) só no .env, nunca no git
  ou no chat
- Todas as tabelas com coluna usuario_id
- Guardar só oferta, preço e link. Sem dados pessoais de membros dos grupos
- Marketplaces no futuro: APIs oficiais, sem scraping agressivo
- Código simples, nomes claros, comentários em português

## Comandos
- Rodar: python main.py
- Testar: pytest


## Formato dos arquivos YAML
- Respeitar a estrutura e a hierarquia dos   arquivos de configuração
  existentes. Não mover, aninhar ou misturar chaves de um arquivo em
  outro sem eu pedir. Antes de alterar qualquer arquivo de configuração,
  mostrar como vai ficar e esperar minha aprovação.