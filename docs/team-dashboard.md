# Dashboard do time (ClickUp 86bd0jxy6, Pedro 7/12: "faz 100% do dashboard pro time")

Página: **https://claude.ai/artifact/WPAz3E6UvwuzECFZcYQAp2** ("Pool Profits Team Dashboard", tipo Data). Lê um arquivo só,
`page.json`, anexado ao artifact; 4 fontes (accounts, alerts, daily, wins) apontam para o mesmo arquivo e o loader da página
pega cada lista. Não tem consulta ao vivo (o GHL não tem conector): o arquivo é refeito 1x por dia útil.

Coletor: `scripts/pp_team_dashboard.py` (só leitura; ~5 min, Pool Profits + as 6 franquias Pool Duck de
`config/team_dashboard.json`; contas de `config/inactive_accounts.json` puladas). Saída em `reports/team-dashboard/`
(gitignored): `<data>.json`, `latest.json`, `page.json`. `--page-only` refaz o page.json sem chamar a API.

O que mede por conta: leads novos 1/3/7/30 dias por origem (tags do contato, depois `source` do card; importação em massa,
QuickBooks e spam fora), Google Ads 3 dias × ritmo dos 30 dias, Won 7/30 dias, cards movidos, leads das últimas 2 semanas
parados em New Lead 3+ dias, textos esperando resposta, mensagens digitadas pelo time (lastManualMessageDate), SMS com
falha em 7 dias (25 conversas mais recentes; 30003-30006 fora), ERRO do `pp_call_check` (linha que não toca ninguém).
IVR em draft de propósito fica em `config/team_dashboard.json` → `known` (vira nota, não urgente).

## Rodada diária (passo 9 da rodada diária de `docs/new-account-review.md`)

1. `python3 scripts/pp_team_dashboard.py --summary` (guardar o resumo impresso).
2. Subir o arquivo: Artifact publish `url` = o link acima, `asset: true`, `file_path` = `reports/team-dashboard/page.json`
   → novo `/_blob/<id>`.
3. ArtifactData `get` dos 4 `datasets/<id>` (accounts, alerts, daily, wins) para pegar `version`, depois UM `batch` de
   `update` com `source.url` = o blob novo e `updated` = `{at: <agora ISO Z>, by: "Pedro"}` (if_version de cada um).
4. Apagar o blob anterior (Artifact `delete` com `url` + `path` = id antigo) — nenhum dataset aponta mais para ele.
5. ClickUp: o resumo (inglês, eu = Pedro) como comentário na tarefa 86bd0jxy6 só quando houver **urgente** ou Won novo;
   urgente que é meu (ligação, A2P/SMS falhando) eu resolvo na hora pelo roteiro normal. Nada novo → sem mensagem.
6. Resumo de 3 em 3 dias dos clientes de Google Ads (pedido da Val): segunda e quinta, a seção "Google Ads clients"
   do resumo vai no mesmo comentário.
