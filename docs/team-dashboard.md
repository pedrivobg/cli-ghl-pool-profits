# Dashboard do time (ClickUp 86bd0jxy6, Pedro 7/12: "faz 100% do dashboard pro time")

Página pública (Pedro 7/12: "HTML para colocar publicamente"): **https://n8n.vortexsystems.tech/webhook/team-dash?k=<chave>**
— a chave de leitura fica só no nó "Check viewer key" do workflow n8n "Team Dashboard (team board page)"
(`c7AKOYjXblWMtsrW`); nunca no repo. Página: `site/team-dashboard/index.html` (HTML puro, gráficos em SVG, celular). Dados embutidos no placeholder `/*DASH_DATA*/null`; o workflow guarda o HTML pronto na tabela n8n "Team Dashboard"
(`gpxvtCyeQpR7bqRu`, linha `key=page`) e responde com `noindex`/`no-store`. Webhook com `ignoreBots`: curl/headless sem
User-Agent de navegador recebe 403 "Authorization data is wrong!" (testar com UA de navegador). O artifact antigo
(claude.ai/artifact/WPAz3E6UvwuzECFZcYQAp2) foi substituído.

Na página: frase do dia + KPIs com variação, fila "Fix today / Look at / Wins", leads por dia por origem (clicar na legenda
ou na origem filtra), Google Ads 3 dias × ritmo, tabela de todas as contas (ordenar, buscar, filtrar status) e gaveta por
conta (`#acc=<id>&tab=<aba>`): leads (clique = contato no CRM), textos esperando (clique = conversa), cards parados, wins,
linhas e SMS com falha; botões Open account / Pipeline / Conversations / Workflows. Botão "i" explica cada métrica.
Links do CRM: app.poolprofits.com (Pool Profits) e portal.poolduck.com (Pool Duck).

Coletor: `scripts/pp_team_dashboard.py` (só leitura; ~5 min, Pool Profits + as 6 franquias Pool Duck de
`config/team_dashboard.json`; contas de `config/inactive_accounts.json` puladas). Saída em `reports/team-dashboard/`
(gitignored): `<data>.json`, `latest.json`, `page.json`. `--page-only` refaz o page.json sem chamar a API.

O que mede por conta: leads novos 1/3/7/30 dias por origem (tags do contato, depois `source` do card; importação em massa,
QuickBooks e spam fora), Google Ads 3 dias × ritmo dos 30 dias, Won 7/30 dias, cards movidos, leads das últimas 2 semanas
parados em New Lead 3+ dias, textos esperando resposta, mensagens digitadas pelo time (lastManualMessageDate), SMS com
falha em 7 dias (25 conversas mais recentes; 30003-30006 fora), ERRO do `pp_call_check` (linha que não toca ninguém).
IVR em draft de propósito fica em `config/team_dashboard.json` → `known` (vira nota, não urgente).

Regras das métricas (conferidas 7/12 contra a API):
- Só contam os pipelines com "lead" no nome ("Pool Leads", "1. Leads", "Leads --> Sales Pipeline"); sem nenhum, todos.
  "Pricing Update" (Sunwave: 384 cards de clientes do QuickBooks em 1/12 viravam 65 "leads"), "Customer Service",
  "Hiring", "Cold Call Outreach", "Franchise Development" não são leads.
- Cards: os 300+ mais novos **mais** todos os cards das etapas Won, `status=won` e a 1ª etapa aberta (`opps_by`), para
  Won e New Lead não dependerem do limite de páginas.
- Conversas: pagina `/conversations/search` com `startAfterDate` até passar de 7 dias (Sunwave tem 500+ por semana; antes
  parava em 100).
- Cards criados por mim depois do fato (retroativo) ficam em `config/retro_cards.json` e contam como Import, não lead novo
  (Pool Palooza 8/12: 305 cards de quem ligou e ficou sem card).
- Textos esperando = última mensagem do cliente por SMS/chat/DM; e-mail fica fora (era newsletter, fatura, oferta de SEO:
  Sunwave mostrava 105).

Marca (do kit Elementor de poolprofits.com): Jost 600/500 (títulos, botões), Inter 400 16px (texto); #0F1A26 tinta,
#1C1678 índigo, #1A56DB azul, #0776FB azul vivo, #DCE6F0 linha, #EEF4FA/#F6F9FC fundos; raio 7px (botões/campos),
15px (painéis); espaços 4/8/12/16/24/32/48/64. Sem modo escuro (o site não tem). Status só com cores da marca + ícone +
texto (Fix today índigo, Look at linha, On track azul claro, Not live contorno).

## Rodada diária (passo 9 da rodada diária de `docs/new-account-review.md`)

1. `python3 scripts/pp_team_dashboard.py --summary` (guardar o resumo impresso).
2. `CRM_GUIDE_ADMIN_KEY=… python3 scripts/pp_team_dashboard_publish.py` (embute o page.json no HTML e publica;
   `--out x.html` só gera o arquivo local para conferir).
3. Conferir no navegador (ou Playwright com UA de navegador) que a data "Updated" mudou.
4. ClickUp: o resumo (inglês, eu = Pedro) como comentário na tarefa 86bd0jxy6 só quando houver **urgente** ou Won novo;
   urgente que é meu (ligação, A2P/SMS falhando) eu resolvo na hora pelo roteiro normal. Nada novo → sem mensagem.
5. Resumo de 3 em 3 dias dos clientes de Google Ads (pedido da Val): segunda e quinta, a seção "Google Ads clients"
   do resumo vai no mesmo comentário.

## Histórico
- 7/12: revamp pedido pelo Pedro ("não pode parecer IA", manual de marca do site) + conferência das métricas: pipeline
  "Pricing Update" da Sunwave contava como lead (85 → 10 em 7 dias), conversas paravam em 100 (Sunwave 550), Won/New Lead
  limitados pelos cards mais novos, textos esperando com e-mail/form/reação (Sunwave 105 → 10). Conferido com a API
  (Bahama Blue 15, Stay Fresh 10, Reign 5 leads em 7 dias). Testado no ar (desktop/celular, links do CRM). Link mandado à
  Val e ao Frank no comentário da `86bd0jxy6` pedindo feedback → ajustes conforme a resposta.
