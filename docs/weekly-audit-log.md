# Auditoria semanal — registro

## 05/11/2026 (qui)

- **Contas**: 64 da Pool Profits (dump + `pp_audit`), 10 da Pool Duck, 2 da BurchTech. Bug corrigido em `_common.py`: com
  `GHL_AGENCY` o `DUMP` ia para `dump/` (11 pastas Pool Duck/BurchTech misturadas, movidas para `dump/<agência>`).
- **Corrigido e testado**: Clear Pool IVR (ligação real atendida de hoje → SMS certo); Stay Fresh (6 cards + filtro STOP,
  `sf_stop_guard.py`); Bahama Blue (missed call no IVR + 2 fluxos de outras contas em draft); `pp_fix` em Wrigley,
  Sunwave, YardSpring, Precision, Simple, SwimReady, Signature, Clean Co, Corolla, Aqua Clear (tarefas sem responsável,
  merge fields, link de agendamento sem horário → "responda/ligue"); Corolla `a2p_verification_number`; Aqua Clear link de
  review da Clear Pool → o dela; YardSpring/Corolla/Aqua Clear 3 SMS com link de calendário sem membro.
- **Ao vivo ok**: páginas da semana (Poolheads obrigado, NorTex promo, LWR comercial/Google/FB, Pool Shack contato) = 200;
  snippets Pool Shack e Bluewater no ar; leads novos desde 29/10 com tag de origem e card (exceto Southern, 1 caso);
  contatos novos sem tag = spam de eleição (Sunwave, Reign).
- **Check-in (rodízio)**: Clear Pool Tucson (Derek), NorTex (Fareed), The Pool Shack (Rob) — rascunhos no e-mail.
- Tarefas novas: 86bcz86jw (contas no snapshot antigo), 86bcz86m8 (Southern lead sem card), 86bcz86nd (Pool Duck LWR/WC).

## 12/11/2026 (qui)

- **Contas**: 67 da Pool Profits (dump `--all` + `pp_audit` + `pp_fleet_check` + `pp_call_check`), Pool Duck (LWR, Odessa, WC) e
  BurchTech (Pool Keepers, Bluewater).
- **Corrigido**: BluVantage AdWords Call In sem gatilho desde 11/11 (recriado + 2 cards); Friendly Business Name em 4 contas
  (Review Request); Capital No Response duplicado; sobra ZZ TEST na Ekahi (minha). Trava nova no `pp_mirror` (não cria o que
  já existe ao vivo).
- **Check-in (rodízio)**: Precision (Dane), Sunwave (Davey), Bahama Blue (Andy) — rascunhos no e-mail.
- Tarefas novas: 86bd2t1kt (Southern leads sem card), 86bd2t1mq (Application Passwords); comentários em 86bd1b3b5 e 86bcz86jw.

## 19/11/2026 (qui; concluída sex 20/11 ~19h30 UTC — a sessão reiniciou no meio)

- **Contas**: 67 da Pool Profits (dump `--all` + `pp_audit` + `pp_fleet_check` + `pp_call_check`), Pool Duck (`pp_call_check` 0 ERRO);
  leads novos 12/11–20/11 em todas as contas de cliente (contatos "new lead" sem card, por contato).
- **Achados → tarefa 86bd5n0h3**: Sunwave Won Stage → 2 etapas inexistentes + Marketing IVR sem usuário; Pool Smart OC
  Current Customer/DND ouvem pipeline inexistente; ABC/Leisure Website Form Fill sem usuário; Orange Tree chat widget
  inexistente; Pool Palooza 3 ligações sem card; Corolla "Bruce Wayne"/"Peter Parker".
- `pp_call_check`: ERRO só em IVR draft de propósito (Dream Pools, Ponchos, Blue Lagoon desde 17/11).
- [Aprovar] parados (cliente vê): West Coast Service Agreement, Cleverblu sticker, Pool Shack Rob.
- **Check-in (rodízio)**: Southern, Stay Fresh, YardSpring — rascunho no e-mail.

## 26/11/2026 (qui)

- **Contas**: 69 da Pool Profits (dump `--all` 6149 chamadas + `pp_audit` + `pp_fleet_check` + `pp_call_check`), Pool Duck (12 contas:
  `pp_call_check` 0 ERRO, `pd_pipeline_audit` = nenhum fluxo publicado no pipeline antigo, todos os cards no "01. Pool Leads"),
  BurchTech (`pp_call_check` 0 ERRO). Scripts novos: `pp_week_leads.py` (leads da semana sem card), `pp_sms_failed.py` (SMS
  bloqueado por A2P/operadora; 30006 = fixo, ignorado).
- **Leads 19–26/11**: 233 na Pool Profits, 4 sem card (Signature spam, BluVantage card apagado pelo cliente, Pool Palooza GBP
  = fluxos do Todd, Wrigley cliente atual); Pool Duck 19, 1 sem card (East Orlando: card criado e apagado às 18:02).
- **SMS bloqueados (`pp_sms_failed.py`, tarefa 86bd772rb)**: 30034 em WP Pools (25 follow-ups; A2P espera DNS go.wppools.com),
  East Orlando (A2P não enviado, sem site), West Coast (brand FAILED), Cleverblu (última falha 21:57 de 25/11, campanha VERIFIED 21:34 →
  conferir o próximo envio). Stay Fresh 3× 30008, Sunwave 1× saldo insuficiente (20/11).
- **Corrigido e testado**: East Orlando missed call → também e-mail ao dono (SMS depende do A2P; ZZ TEST para o Pedro ok, apagado).
  Sunwave "Marketing - IVR" → "Assign to user" sem usuário → David (`sw_ivr_assign.py`, ZZ TEST ok,
  apagado, call_check ok). `pp_audit`: falsos ALTA removidos (formId do Google Lead Form, `message.chatWidgetId`).
- **86bd5n0h3**: #1 Sunwave Won sem efeito (só existe Won Weekly), #2 corrigido, #5 Orange Tree falso positivo (widget existe),
  #6/#7 sem novidade; resta #3/#4 (Frank confirmar Pool Smart / ABC / Leisure) → 27/11.
- **Ao vivo ok**: vigia Basecamp 190 execuções sem erro (post BluVantage 25/11 entrou sozinho); Clear Pool VM de volta ao MP3 do
  Derek; Poolheads Thanksgiving ativo (1 ligação hoje; quem já tinha a tag "missed call" não recebe o SMS de feriado = mesmo
  comportamento do normal); páginas da semana 200 (Passion ChatGPT LP + obrigado, Sparkling obrigado ×2, Clear Pool obrigado,
  poolheadscare.com + /holidays, go.cleverblu.com).
- **Não checado**: snippets Pool Shack/Bluewater (`status` 401 — Application Passwords fora deste container, 86bd2t1mq).
- **Achados**: Pool Duck WC "Facebook - Qualified Lead (Form Fill)" publicado com token no `pixel_id` (desde 03/11, nunca
  avisado) → rascunho para a Val no e-mail. Passion: 19 fluxos em draft desde 17/11 (pedido do Frank, intencional).
- **Check-in (rodízio)**: Passion Pool Care (John), Sparkling Clear (Robert), Simple Pool Care (Nathan Taylor) — rascunhos no e-mail
  "[Pool Profits] Auditoria semanal – 26/11" (enviado ~00h UTC 27/11, não lido), junto com o rascunho do pixel da WC para a Val.

## 03/12/2026 (qui)

- **Contas**: 69 da Pool Profits (dump `--all` 6242 chamadas — 1ª tentativa caiu no proxy e foi refeita — + `pp_audit` + `pp_fleet_check`):
  ALTA igual a 26/11 (ACORB entrou com 0). NorTex "notify NO" no fleet = falso positivo: o ramo Low NPS agora começa com o
  if/else "Texting hours?" (janela do Frank, 2/12); SMS de feedback + aviso à equipe conferidos dentro dele.
  `pp_call_check`: Pool Profits só IVRs em draft de propósito (Dream Pools, Ponchos, Precision, toll-free); Pool Duck 0; BurchTech 0.
- **Leads 26/11–3/12** (`pp_week_leads`): 272 Pool Profits / 26 Pool Duck. Sem card: cards apagados pelo cliente (Clear Pool 3,
  Corolla 1, Sunwave 1), 5 FL na Pool Time (limpeza combinada), 3 testes do Chris (Pool Time), Pool Palooza 34 ligações GBP
  (fluxos do Todd; comentado em 86bcz86jw). Corolla: card apagado pelo Josh, follow-ups seguem (apagar ≠ Lost).
- **SMS** (`pp_sms_failed`): 30034 WP Pools 38 (A2P parado no DNS) e Clear Conceptz (inativa); 21612 Precision = Mariel (VA, +63)
  nos avisos de lead → tarefa 1k5hqkff099; 30007 BluVantage 1, 30008 Stay Fresh 2 / Simple 1.
- **Entregas da semana ao vivo**: Corolla LPs (leads reais 1/12 e 2/12 + Repairs do Pedro), Cleverblu /instant-quote/ com o
  endpoint F4CE… e 3 forms (lead real 2/12 com tipo/cidade/CEP), Pool Time / Sunwave forms do CRM (leads reais com card),
  Poolheads/Reign/Clear Pool LPs 200. Clear Pool LPs sem envio real ainda (Pedro).
- **Corrigido**: Pool Duck WC "Facebook - Qualified Lead (Form FIll) (Pool Leads)" — `pixel_id` tinha o token (desde 03/11) →
  Pixel ID da conta (mesmo do fluxo de ligação; backup, releitura ok; evento = Events Manager no próximo lead, Val).
  9 contatos "pedro@poolprofits.com" sem tag (criados por avisos de teste por e-mail) apagados com backup (BluVantage, Clear Pool,
  Cleverblu, NorTex, Orange Tree, Southern, Stay Fresh, Pool Shack, YardSpring); regra no CLAUDE.md, limpeza no `cb_instant_quote.py`.
- **Bloqueio**: conector n8n sem login desde 3/12 (rotina não marca visível no Basecamp nem grava ledger/check-ins) → Pedro.
- **Check-in (rodízio)**: Corolla (Josh), Damon's Pool Care (Damon), Wrigley's Pool Co (Shane) — rascunhos no e-mail.

## 10/12/2026 (qui)

- **Contas**: dump `--all` (6379 chamadas, 690 s) + `pp_audit` + `pp_fleet_check`: ALTA igual à semana passada (contas internas/demo, Pool
  Palooza sistema próprio, Pool Smart OC gatilhos antigos 86bd5n0h3). `pp_call_check`: Pool Profits só IVRs em draft de propósito; Pool Duck 0; BurchTech 0.
- **Achado novo**: YardSpring — 36 fluxos em draft desde 5/12 23:35 UTC (`paused: workflow-scheduled-pause`, usuário de agência) com
  cliente ativo → tarefa 1k5hqkffwz5, topo do e-mail (não religado sem OK).
- **Leads 3–10/12**: 244 Pool Profits (30 sem card: Pool Palooza 23 orquestrador pausado, Poolheads 3 card apagado pelo time, Sunwave 4
  trabalhados à mão) / 37 Pool Duck (0 sem card).
- **SMS**: 30034 WP Pools 9 (DNS/A2P 86bd772rb), Precision 30006/21612 (1k5hqkff099), isolados.
- **Semana entregue/testada**: Passion linha Meta + LP de Natal (envio real), Sparkling/Reign voicemail, West Coast brand reenviada,
  migração V9 nas 5 contas (Clear Conceptz com merge das 2 pipelines). Páginas Passion/LWR 200; go.wppools.com sem DNS (conhecido).
- **Pendentes conhecidos**: South OC (Won→Ads, link de review), ACORB (Won→Ads, Val), Smart Chem em montagem. Não feito: dump/audit completo de Pool Duck/BurchTech (só ligações + leads).
- **Check-in (rodízio)**: Signature Pool Care (Nicholas), Blue Lagoon (Caila/Destiny), Reign (Stephen) — rascunhos no e-mail
  "[Pool Profits] Auditoria semanal – 10/12" (thread 1a2623f9f126b857, que virou o e-mail único; o "Tudo que é seu" foi arquivado).
- **11/12 14:00 UTC (aprovado pelo Pedro)**: check-ins postados e visíveis ao cliente — Blue Lagoon (Basecamp 10598566429) e Reign
  (10598566495). Signature NÃO postado e tirado do rodízio (Pedro 11/12: cliente pausado/inativo).
