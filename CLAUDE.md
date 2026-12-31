# Contexto para o Claude — cli-ghl-pool-profits

- Cliente/agência: **Pool Profits** (GHL de agência, nicho de limpeza de piscina nos EUA).
  Operador: Pedro. Snapshot atual: **V9** (guia: Implementation Guide v1.0, 25 workflows em 9 pastas).
- Base do CLI copiada de `pedrivobg/cli-ghl-ff` (Fórmula Fitness). Lá: 1 sub-conta, PIT.
  Aqui: **todas as sub-contas** via token Firebase de agência (`utils/agency.py`).
- Credencial: `GHL_FIREBASE_REFRESH_TOKEN` (env do ambiente ou `.env`). Nunca imprimir,
  logar ou commitar. `dump/`, `reports/`, `backup/` são dados de clientes — gitignored.
- Sub-conta **modelo**: **Snapshot Pool Profits** (`Kvdj7o189zlS3caaCNuX`) desde 21/12 (Pedro: sim; a Southern Pool + Outdoors
  cancelou e está pausada desde 18/12, todos os fluxos em draft — nunca usar o dump dela como modelo). Prioritárias (calls com clientes):
  Passion Pool Care, Stay Fresh Pools, Bahama Blue Pool & Spa, The Pool Shack, The Pool Keepers
  (`config/priority.json`). Estado-alvo: `docs/modelo-southern.md`.
- Fluxo: `pp_dump.py --priority` → `pp_audit.py` → `pp_compare.py` → revisar → aplicar
  (`pp_mirror` → `pp_forms` → `pp_fix --drop-booking`). Histórico: `docs/execucao-*.md`;
  pendências do Pedro: `docs/TODO.md`.
- **Conta nova sem private key** (Pedro 10/11): o questionário cria a sub-conta; eu faço o resto pelo token de agência
  (`scripts/pp_new_account.py`: custom values + fuso do survey, Business Profile do A2P, encaminhamento, campanha e envio do
  A2P quando o site carrega) + a sequência do modelo + auditoria + guia do CRM. Roda sozinho 1x por dia útil (item diário
  do n8n para a rotina "GHL Tasks"; passos em `docs/new-account-review.md` → "Rodada diaria") e comenta na tarefa "Create GHL Account For Client <nome>" (lista
  `901417290241`; o texto dela vem do workflow "Lead Closed - Welcome Aboard" da sub-conta Pool Profits). Passos humanos
  que sobram: cliente aponta o DNS (CNAME go → sites.ludicrous.cloud; Frank conecta o go.<domínio> ao site "New A2P
  Verification") e a 1ª compra de número da sub-conta (verificação de identidade do GHL, Persona).
  Revisão passo a passo + critério de pronto: `docs/new-account-review.md`.
- **Guia do CRM** (todo cliente, antes da pre-meeting do go-live; Pedro 09/11): página interativa padrão
  `site/crm-guide/` hospedada no n8n (`pp_crm_guide.py` → `pp_crm_guide_publish.py` → link público
  `n8n.vortexsystems.tech/webhook/crm-guide?c=<key>` → Frank envia ao cliente; respostas na tabela n8n "CRM Guide
  Answers"). Passos em `site/crm-guide/SCHEMA.md`.
- Conta nova (onboarding): `pp_onboarding_fill` (+ fuso) → custom values do GHL (`a2p_verification_number` = número
  do GHL, friendly name como no site) → `pp_mirror --apply` → `pp_forms` → `pp_nps` → `pp_fix --drop-booking
  [--include-drafts --skip "In Communication Stage"]` → `pp_tags_missing` → `pp_skip_tag` → `pp_line_tag` →
  missed-call nativo off → Sequential Call Routing draft → `pp_audit` + `pp_ready.py` (usuário = representante
  do Business Profile em todo aviso/tarefa). Sem Google conectado o link de review vem do `google_review_link`.
- Master do snapshot = sub-conta "Snapshot Pool Profits" (`Kvdj7o189zlS3caaCNuX`) = o próprio modelo (21/12): mudança de
  modelo se faz direto nela → Pedro clica Refresh no snapshot (não vai para o TODO). Master sem usuário: o `pp_mirror`
  põe o usuário principal da conta nos passos de atribuição/aviso e o Review Request mantém o status da conta. PDF do sistema para cliente (funis, funil de vendas, automações, todas as mensagens com código A#/M#):
  `pp_snapshot_guide.py --for "<cliente>"` (textos em `config/snapshot_guide.json`; nome novo de workflow → descrever lá).
  Revisão do que está NO AR numa conta (ativas, gatilho, tempos, texto real, resposta, próximo passo, linha do tempo
  simulada, decisões): `pp_automation_review.py <slug>` com `config/review/<slug>.json` (Ekahi, 22/10).
- **Áudio/arquivo que eu não abro = nunca dizer isso ao time/cliente** (Pedro 7/12: respondi à Val "your voice note won't play on my end"; para eles eu sou o Pedro, e o áudio toca para ele). Áudio do ClickUp: `scripts/cu_voice.py <message_id> <canal|tarefa> [--date ms]` baixa e transcreve (o MCP devolve o áudio como mensagem vazia; a busca de comentários do app traz o link). Sem saída → perguntar ao Pedro em particular, nunca ao time.
- **Arquivo em qualquer plataforma = eu baixo** (Pedro 17/11): nunca dizer ao time/cliente que não consigo baixar nem
  pedir reenvio em outro lugar; e-mail de notificação do Basecamp traz link `storage.app.basecamp.com/.../email/download/…`
  que baixa com `curl` sem login. Link `clickup-attachments.com` (chat/vídeo/anexo) → `scripts/cu_file.py <url>` (link assinado,
  testado 9/12). Sem saída → perguntar ao Pedro **com o link direto clicável do arquivo** (detalhe em `docs/TODO.md`, regras da rotina).
- **Basecamp: post novo visível ao cliente — SEM clique do Pedro, nunca** (Pedro 23/11 e 24/11; vale acima do item 5 do
  prompt da rotina, que ainda fala em curl). 1) `create_message` **sem** o campo `visible_to_clients` (esse campo e o
  `set_client_visibility` pedem confirmação humana e travam: nunca usar) → o post nasce só para o time. 2) Logo depois, pelo
  **conector n8n** (o `curl` para o n8n é bloqueado na rotina; foi isso que deixou posts escondidos em 23-24/11):
  `execute_workflow {workflowId: "PkZYrNmhEMVNvltr", executionMode: "production", triggerNodeName: "Make visible request",
  inputs: {webhookData: {method: "POST", body: {bucket_id: <projeto>, recording_id: <post>}}}}`. 3) Conferir com `get_by_url`
  que `visible_to_clients` = true; senão e-mail ao Pedro. O webhook guarda o post na tabela n8n "Basecamp Visible Posts"
  (`n0wKfvJQD64aHQaH`) e o vigia "Basecamp - manter visivel ao cliente" (`60GANo1enQkUUXDP`, a cada 15 min, 30 dias)
  reaplica a visibilidade — algo escondeu o post da Clear Pool às 13:03 de 24/11 e o vigia desfaz isso sozinho (testado:
  escondido → visível em <1 s). Fora da rotina o curl também funciona. Credencial OAuth2 "Basecamp OAuth". Erro temporário do Basecamp (522 Cloudflare, 30/11): o webhook tenta 3x (5 s) e só
  então responde `{"ok":false,"status":N}` (HTTP 200: o proxy Easypanel troca 502 pela página dele) + e-mail; o vigia NÃO
  avisa 5xx (tenta de novo em 15 min) e só manda e-mail em 401/403 (= Reconnect na credencial), no máximo 1 por hora. Comentário em post que o cliente já vê herda a visibilidade: não precisa.
- **Dashboard do time** (Pedro/Val, 7/12; `docs/team-dashboard.md`): página pública com chave no n8n (`n8n.vortexsystems.tech/webhook/team-dash?k=<chave do nó "Check viewer key">`, workflow `c7AKOYjXblWMtsrW`), as duas agências. Todo dia (passo 9 da rodada diária): `pp_team_dashboard.py --summary` → `pp_team_dashboard_publish.py` (`CRM_GUIDE_ADMIN_KEY`, a mesma do guia do CRM). Visual = manual de marca do site (Jost/Inter, azuis da marca, raio 7/15px, sem cara de IA; Pedro 7/12): mudança na página segue `docs/team-dashboard.md` → "Marca". Métricas: só pipelines com "lead" no nome, conversas paginadas, texto esperando = SMS/chat (sem e-mail/form/reação). Link só para o time (tem nome de contato).
- **Conta com sistema próprio do cliente** (Pedro 8/12, Pool Palooza): nunca V9 por cima (`pp_fleet_migrate` já recusa conta sem "Pool Leads"); corrigir só a falha, de preferência como passo novo num fluxo que JÁ é deles (não criar fluxo novo: eles já têm muitos) e fazer o retroativo do que ficou faltando. Pool Palooza: ligação nas linhas GBP/Ads/FB → card em 1. Leads > New Lead pelo "TAG Orchestrator" (pausado 8/12; **RELIGADO 11/12 com filtro "contato novo"** depois do sim do Todd em 9/12: card só se o contato foi criado há < 1 dia, cliente antigo que liga não ganha card; Todd avisado 11/12; Todd aceitou as desculpas 16:03 ("No harm no foul… I kind of freaked out": ele trabalha a etapa New Lead à mão, mandando mensagem para cada um) — card a mais em New Lead = trabalho e susto para ele; `scripts/pal_call_cards.py`; `allow_backward: false` + `allowMultipleOpportunity: false` = quem já tem card não duplica nem volta); 305 cards retroativos em 8/12 → Todd reclamou (cliente antigo em New Lead, KPI de lead estragado) e foram APAGADOS no mesmo dia: **retroativo/mudança no pipeline do cliente só com OK do time/cliente antes**; no GHL dele quase nenhum cliente tem tag (90 "customer" em 3.204 contatos; 270 dos 305 eram contato criado pela própria ligação), então não dá para separar lead real de cliente só pelos dados. Card criado depois do fato → id em `config/retro_cards.json` (o dashboard do time conta como Import). Achado nosso (ninguém pediu) → avisar o time mesmo assim; responder só quem perguntou.
- **Pool Keepers sem call** (Pedro 7/12): o Zoom foi oferta nossa; resposta de 8/12 fechou sem reunião. Só marcar call se o Nathan pedir de novo.
- **Proatividade com o time** (Pedro 1/12): silêncio de 2+ dias úteis com Frank/Val/Ed → 1 mensagem curta, humana, sempre diferente, sobre algo real (item n8n `proactive-checkin-<data>`; regras em `docs/inbox-watch-routine.md` "Proatividade com o time"; histórico na tabela n8n "Team Check-ins" `yIT8qv7N3IdDEAbG`).
- **E-mail ao Pedro = UM recap por rodada** (Pedro 16/12, substitui "um por assunto" de 11/12): toda rodada (rotina ou eu) termina com a limpeza completa (tudo lido, pendências adiantadas) e um único e-mail novo não lido "[Passo seu] O que falta de você – <dd/mm>", com o anterior marcado lido; e-mail próprio só para urgência ("[URGENTE] …"). Regra no topo do docs/TODO.md e no nó "One batch for Claude" do n8n `ktHFt1DCNDSxWHjd`.
- **Destinatário = confirmar com o Pedro** (28/12): em assunto pessoal ou sensível, mostrar cada endereço e esperar o ok dele antes de enviar ou agendar. Caixa genérica (sales@, web@, hello@, success@, login@) pode ser lida por mais gente: nunca deduzir que é só de uma pessoa pelo nome ou assinatura.
- **Recap nunca copiado do anterior** (Pedro 28/12): montar do zero pelo `docs/TODO.md` e conferir "Concluído há pouco" + log + estado ao vivo antes de pedir algo a ele. Terminou algo depois de mandar um recap → corrigir o recap na hora. Vídeo do app no celular: ENTREGUE 28/12 (não há mais passo de Android).
- **Inbox só com o que pede ação** (Pedro 7/12): e-mail não lido = só o que precisa de resposta/ação minha, do Pedro, do time ou do cliente; o resto (notificações do ClickUp, Daily Summary, Skool, Skimmer, avisos do GHL, threads time↔cliente sem pergunta para mim) eu marco lido em toda rodada (regra no topo do docs/TODO.md, que a rotina lê em toda rodada; o prompt dela só o Pedro edita).
- **14/12 (limpeza + reunião semanal)**: recap da limpeza = **um e-mail só** (`docs/limpeza.md` passo 7). Edição de site
  (WordPress/Elementor) pedida ao time sem marcar o Pedro → Atif (ClickUp `124207249`), não [Passo seu] (regra no TODO).
  Scripts novos: `sf_start_noalert.py` (Stay Fresh: START/unstop não vira card nem avisa o dono), `wr_call_thanks.py`
  (Wrigley's: SMS "Thanks for calling" também nas linhas Ads/LSA), `pp_a2p_contact_form.py` (form "none" na /contact-us do
  site do A2P → "Landing Page - Optin Form" da conta; Snapshot + 6 contas corrigidas, roda no passo 4 do `pp_new_account`).
  Avisos internos dizem "Pool Profits app" (nunca "GHL app") em toda a frota das 2 agências, scripts-fonte incluídos.
- **15/12 (limpeza)**: Ed decidiu tags padrão (existing customer = **Current weekly service**; Won - One Time fica; tags internas e não
  usadas ficam; checar toda automação antes de renomear — plano em docs/TODO.md), Puddle Jumper só com 480 novo (Ed autorizou a compra
  quando aparecer; checar todo dia). Scripts novos: `ph_lp_leak.py` + `ph_a2p_leak.py` (Poolheads: CRM só leak detection, inclui seções
  globais e schema), `pdf_reminder_timing.py` (Pool Duck franquia: lembretes antes do call; conta SEM número por decisão do Pedro 15/12: SMS falham "Trial mode", só e-mail; ninguém pediu número, não sugerir de novo até Ed/Jonathan pedirem SMS), `bl_derwin_to_caila.py` (Blue Lagoon).
- **17/12 (fechamento do ano)**: tags padrão do Ed = `scripts/pp_tags_standard.py <loc> --apply` (só cria as 37; rodar em conta nova
  e na Snapshot). **Renomear tag antiga só tudo junto** (Southern/modelo + Snapshot + scripts): o `pp_mirror` copia da Southern e ~40
  scripts (dashboard, avisos de lead, origens) leem `adwords`/`spam`/`recurring customer`/`existing customer` — trocar só na Snapshot
  quebra; plano de janeiro com o Ed. Pool Keepers: follow-ups M3-M17 em DRAFT (`scripts/pk_followups.py`, `GHL_AGENCY=burchtech`,
  `--verify`/`--alerts`), publicar só depois do call de 6/1. Cliente em outra agência (BurchTech) usa o app LeadConnector, não o Pool
  Profits. Conector Google Drive = conta do Pedro desde 17/12 (antes estava em frank@streamlineresults.com: conferir o `owner` ao criar).
  Tarefa travada em outra pessoa = comentário com dono + data nova; perguntas ao Frank vão numa lista só por dia.
- **Vídeo para cliente sem gravação humana** (Pedro 18/12: "você consegue fazer tudo sozinho"): narração edge-tts grátis + Chromium logado como usuário demo (Login As/token de agência não abrem a tela; usuário demo ativado pelo e-mail que cai no Gmail do Pedro) + CDP screencast + destaques/legendas + ffmpeg. Receita: `scripts/crm_video/README.md`. 1º vídeo: "Managing your leads" (aprovado 18/12, Drive do Pedro). Voz sintética nunca diz "Pedro here". Drive pelo conector só até ~7 MB (comprimir ou anexar o original no ClickUp por `request_attachment_upload`). Não pedir ao Pedro para gravar Loom. **Vídeo do app no celular** (Pedro 21/12: tem que ser o app Pool Profits, não a versão web): a nuvem não roda emulador → sessão LOCAL do app de desktop (pasta `poolvideo` no Windows do Pedro) com a janela do Vincular ao Celular: captura com ffmpeg e cliques/arrastos por eventos de mouse funcionam (testado 27/12). Desta nuvem dá para LER a sessão local (`list_events`), não mandar mensagem. Cortar sempre a barra de status do celular (Pedro 27/12). Detalhes em `scripts/crm_video/README.md`.
- **n8n mudou de endereço** (28/12): agora `n8n.vortexsystems.tech` (o domínio antigo `valenteai.cloud` venceu em 24/12). Mesmos caminhos `/webhook/…`. Trocado no repo e nos 2 fluxos do GHL que chamavam o antigo ("Form -> create" da Pool Profits = questionário → sub-conta nova; "ChatGPT Ads Call - OpenAI Conversion" da Passion). O domínio antigo NÃO será renovado (Pedro 28/12): link antigo que aparecer em qualquer lugar = trocar pelo novo; nunca usar `valenteai.cloud`. Callback nova (`/rest/oauth2-credential/callback`) cadastrada pelo Pedro no app do Basecamp e no Google Cloud em 28/12 (Reconnect ainda não testado).
- **Fim de ano 2026** (Val 23/12, Team Calendar no Google Agenda): escritório fechado 24 e 25/12; outras datas de folga ficam nesse calendário (sem conector daqui). Nada do time sobre horas em feriado (assunto do Pedro com o Ed). Feriado dos EUA = sem check-in; respostas no próximo turno.
- **Cloudflare do time** (31/12): conta "Hello@poolprofits.com's Account" = domínios dos clientes; membros admin: hello@, web@, success@, frank@, vik@, pedro@.
  O conector Cloudflare desta sessão está no login do Vik (não do Pedro) e enxerga essa conta: usar só para LER, nunca mudar DNS/membros/senha sem pedido.
  "Quem entrou?" → `GET /accounts/{id}/logs/audit?since&before&actor_email` (inclui visualizações e LOGIN com IP) e `/audit_logs` (só mudanças). 2FA por membro:
  `GET /accounts/{id}/members` → `two_factor_authentication_enabled` (31/12: só web@ e pedro@ ligados). Login de NY em 29/12 no hello@ não foi o Pedro: só leitura, nada mudou.
- **Cancelamentos** (análise 21/12): Southern, Simple Pool Care e Bluebird não saíram por causa do CRM; o único erro do CRM achado foi um e-mail com nome de outro cliente que o snapshot mandou na Southern em outubro (corrigido). Nome de outro cliente em fluxo = conferir sempre em conta nova/espelhamento.
- **TODO/log sem dado de contato de cliente** (28/12): commit com e-mail/telefone de cliente foi barrado; escrever pelo nome da linha/form e buscar os dados na hora.
- **Escrever como gente** (Pedro 15/12: o Ed percebeu "o bot" no e-mail da Westchase): ao time só no turno (seg–sex 9h–13h BRT),
  nunca <30 min depois, curto e simples; ler o histórico do assunto antes e nunca contradizer resposta anterior sem
  "correction"; regra externa (A2P, IRS, Google, prazos) nunca de memória (doc/fonte oficial; dúvida → [Aprovar] ao Pedro);
  WhatsApp do time repassado pelo Pedro → responder no e-mail do assunto. Detalhe: `docs/inbox-watch-routine.md` "Escrever como gente".
- **"limpeza"** (Pedro 4/12): quando ele escrever "limpeza", revisar TUDO (Gmail, Basecamp, ClickUp, ledger, TODO, testes/backups), fazer o que dá, marcar lido, limpar o TODO e só no fim mandar o que é dele — roteiro em `docs/limpeza.md`.
- **Nunca ficar parado esperando aprovação** (Pedro 4/12): ele já deixou tudo em aprovação automática; se aparecer pedido de aprovação/negação, anoto o passo no TODO como pendente, sigo com o resto e tento de novo depois (3/12: ~15 h parado).
- **Merge de contato e compra de número** (Pedro 4/12): merge de duplicado passa direto (sem pedir); compra de número **não é minha nem do Pedro** (Pedro 28/12): quem compra é o time, normalmente o Frank; eu só compro se alguém pediu especificamente ao Pedro para comprar ("buy a number"), e mesmo assim confirmo com o Pedro (29/12: Val pediu o do Meta da Bonneville, Pedro liberou, comprado). Compra que dá timeout: conferir a conta por ~10 min antes de comprar outro. Pedido de setup com número novo (ex.: postal) → peço o número ao Frank e ligo no IVR depois. **Integrações Google Analytics = Val** (Pedro 28/12: ele não tem acesso às contas GA) → nunca pôr GA como passo do Pedro; passar para a Val. Merge pela API: `/contacts/merge` existe mas nenhum corpo testado funciona ("Contact ids not given", 20+ formatos em 4/12) → merge só pela tela (extensão ou Pedro). Compra: `POST backend /phone-system/numbers/location/{loc}/purchase` (`pp_new_account.py`); linha nova no IVR existente: `pd_lwr_ads_ivr.py apply <número>`; tag por linha: `pp_line_tag.py --line <nome> --tag <tag>`.
- **Basecamp: marcar como lido** (28/11): `get_my_notifications` traz ~25 KB por notificação (100 = 500 KB). Usar o n8n
  "Basecamp - nao lidas" (`U7qiAr3rJelimLtB`): `POST https://n8n.vortexsystems.tech/webhook/bc-unreads-3d9e1f7a52c84b06` `{}` → lista
  compacta (sgid, título, projeto, autor, trecho); com `{"readables": [sgid…]}` marca lido (até 100 por chamada; na rotina,
  pelo conector n8n `execute_workflow` como o bc-visible). O Gmail lido NÃO marca o Basecamp como lido.
- **App do cliente = "Pool Profits"** (Pedro 18/11): a agência paga o app próprio (é o LeadConnector com a nossa marca; o
  cliente não precisa saber). Nunca citar "LeadConnector"/"HighLevel" ao cliente/time de cliente. Links: App Store
  `https://apps.apple.com/us/app/pool-profits/id6744033579`, Google Play
  `https://play.google.com/store/apps/details?id=com.PoolProfits`; login = o mesmo de app.poolprofits.com. Conta de cliente em OUTRA agência (ex.: Pool Keepers na BurchTech) não entra no app Pool Profits: lá o cliente usa o app LeadConnector (Pedro 17/12).
- **Testes são nossos** (Pedro, 19/10): para a equipe (Frank, Val, Ed) e os clientes, Pedro e o Claude são
  uma pessoa só. Nunca pedir a eles para testar; testar daqui e, o que precisar de mão humana (ligação,
  UI do GHL/Google Ads), passar o passo a passo para o Pedro. Mensagens para eles só depois de testado.
- **Eu sou o Pedro** (03/11): para a equipe e os clientes não existe "Claude" nem "nós" — tudo em primeira pessoa do
  singular ("I"), assinado como Pedro. Respondo direto no ClickUp e no Basecamp interno (só equipe); Basecamp/e-mail que
  o cliente vê → rascunho para o Pedro aprovar. Exceção (13/11): se alguém do time (Frank, Val, Ed) já pediu/aprovou a mensagem e o
  contexto é claro, mando direto, sem 2ª aprovação do Pedro. Nunca digo "pronto"/"done" sem teste de ponta a ponta com o escopo
  inteiro (form + redirect + obrigado + agendamento + avisos + tracking). Todo teste é apagado depois (contato, card,
  tarefa, agendamento, workflow ZZ TEST) — o cliente não fica sabendo. Tarefas do Pedro: ClickUp lista
  "Pedro – GHL & Automations" (`901422915733`), com prazo e estimativa. Inbox no n8n (`docs/inbox-watch-routine.md`);
  auditoria toda quinta 19h57 BRT (`docs/weekly-audit.md`). Shift: seg–sex 9h–13h BRT (6–10h CT).
- Regras de escrita no GHL: sempre GET + backup em `backup/<slug>/<id>.json` antes de PUT;
  testar em 1 sub-conta e revisar o diff antes de aplicar no resto; não mudar lógica sem
  pedido — correções básicas (nome de outra empresa, custom value vazio, link morto,
  usuário faltando) e status draft/published conforme o modelo.
- Endpoints com mais de um caminho conhecido passam por `Agency.first_ok`; o caminho que
  funcionou aparece no fim do `pp_dump.py` — atualizar a ordem em `agency.py` se mudar.

## Comportamento da API do GHL (verificado ao vivo)

- Workflow PUT valida assets: id de pipeline/etapa/campo de outra location → 400
  `ASSET_VALIDATION_FAILED`. Leituras logo após escrita podem vir defasadas (pipeline,
  listagem pública de workflows, busca de contatos): reler com espera.
- Workflow PUT volta ao padrão toda configuração que o corpo não traz (`allowMultiple` = allow re-entry,
  `allowMultipleOpportunity`, `window`, `timezone`…): `Agency.call` completa com os valores atuais (20/10; antes
  disso 166 workflows perderam o re-entry — `pp_wf_settings.py`). Re-entry off = 2ª entrada ignorada (testado).
- Gatilho: `active` segue o status do workflow (draft → inativo); PUT não liga/desliga.
  Para tirar um gatilho: `DELETE /workflow/{loc}/trigger/{id}` (com backup).
- Pipeline: `PUT services /opportunities/pipelines/{id}` com `{name, stages}` (sem
  `locationId`); etapa sem `id` é criada; ids existentes preservados.
- Inbound webhook: gatilho `type: inbound_webhook`; URL
  `https://services.leadconnectorhq.com/hooks/{loc}/webhook-trigger/{triggerId}`; passo
  `create_update_contact` com `fields` em camelCase (`firstName`, `email`, `phone`,
  `address1`) e valores `{{inboundWebhookRequest.<campo>}}`.
- Missed-call text back nativo: `enableMissedCallText` via `PUT services /locations/{id}`.
- `transcriptionEnabled` do `backend /phone-system/twilio-accounts` NÃO diz se a transcrição de ligação está ligada
  (BluVantage: ligada pelo Pedro, campo false; 17/11). Não afirmar "transcrição desligada" por esse campo.
- Submissão de form não automatizável (Turnstile no `/forms/submit`); testar gatilhos por
  tag/etapa (`pp_e2e.py`) e conferir submissões reais em `/forms/submissions`.
- SMS de workflow usam o template (`attributes.template_id`) — o texto vive no template;
  e-mail guarda cópia do html no passo **e** no template (corrigir os dois).
- Nunca rodar `pp_e2e.py` em conta de cliente (dispara mensagens e notificações reais).
- Filtro de gatilho por tag (formato da UI): `{"field": "contact.tags", "id": "doesnot-have-tag",
  "title": "Doesn't Have Tag", "type": "select", "operator": "index-of-false", "value": "<tag>"}`
  (Has Tag: `index-of-true`, id `has-tag`). Funciona em `pipeline_stage_updated`.
- Forms: ler `GET backend /forms/{id}`; gravar `POST backend /forms/{id}` com `{name, formData}`
  (sem `locationId`); criar `POST backend /forms/` (resposta `{"form": …}`). Campo customizado
  no form = `fields[].tag` com o id do custom field DA CONTA (snapshot traz id da origem).
  O `formData` do GET fica minutos defasado depois de gravar: o conteúdo real é o arquivo da versão mais nova
  (`versionHistory[].formDataDownloadUrl`) — ler dele antes de regravar, senão volta edição recente.
- Form → redirecionar: `formAction.actionType "1"` (`"2"` = mensagem) com **`redirectUrl` e `redirect_url`** (o widget
  lê `redirect_url`; só `redirectUrl` = redireciona para URL vazia = recarrega a página). O GET do form devolve só
  `redirectUrl`: GET → POST apaga o `redirect_url` (quebrou BluVantage 15/10 e Southern 16/10). Gravar sempre com
  `_common.keep_redirect(fd)`. Form **criado** (`POST /forms/`) com os dois campos também perde o `redirect_url`: regravar
  (`POST /forms/{id}`) depois — o form novo responde 404 ao POST por alguns minutos (GET funciona): tentar com espera
  (`nx_ads_forms.py`). Texto solto no form (aviso perto do botão) = campo `type: "h1"` com `label` em HTML (YardSpring/NorTex 27/10). `versionHistory` vem do mais novo para o mais antigo (usar o maior `updatedAt`). A URL aceita
  `{{contact.name}}`, `{{contact.email}}`, `{{contact.phone}}` (valores digitados) e muda a página de cima (iframe ok).
  Telefone com seletor de país (EUA por padrão; sem ele número sem código pode ir vazio): `fields[phone].enableCountryPicker: true`.
- Calendário: link `…/widget/booking/<id>?full_name=&email=&phone=` abre o formulário já preenchido (testado).
  Calendário sem `teamMembers` não tem horário nenhum ("No users found in the calendar"): `PUT services
  /calendars/{id} {teamMembers}` (o PUT mexe em `slotInterval` — mandar o valor antigo junto).
- Disponibilidade do calendário (v2) não fica no calendário (`openHours` vazio): `GET services /calendars/schedules/search
  ?locationId[&userId|&isCustom=true]` (`calendarIds`, `rules` por dia, `timezone`); editar com `PUT /calendars/schedules/{id}
  {rules, timezone}`; conferir com `GET /calendars/{id}/free-slots?startDate&endDate&timezone` (NorTex, 23/10).
- Merge fields em link de SMS: `{{contact.phone}}` sai "(480) 555-1234" (espaço quebra o link);
  usar `{{contact.phone_raw}}`. Filtros liquid (`| url_encode`) fazem o GHL não enviar o SMS.
- Link de review do Google: `writereview?placeid=<location.googlePlacesId>` da própria conta.
- **Ligação nunca pode parar de tocar** (BluVantage 11/11: a migração rodou `pp_master_cleanup --loc` em toda conta e deixou
  genérico o "Sequential Call Routing" PUBLICADO dela → passos Ring sem usuário, tudo na caixa postal). Script em lote nunca
  reescreve passo `ivr_*` publicado nem com usuário/número (travas no `pp_master_cleanup` e no `own_version` do `pp_mirror`).
  Depois de qualquer escrita em lote: `pp_call_check.py --quiet` (as duas agências; roda também no `pp_fleet_migrate` e na
  auditoria de quinta). `meta.ivr[].answeredBy: machine_start` NÃO quer dizer caixa postal: veio assim em ligação atendida
  por pessoa (teste do Pedro e ligação real de 2 min, 12/11). Desligar um IVR que ouve número de outra conta não mexe na
  linha da outra conta (testado 12/11).
- **"O número toca uma vez e cai" = ver primeiro se a conta está pausada** (Capital 31/12): `GET /locations/{id}` → `activeStatusDetails.isActive` false +
  `settings.saasSettings.stripePlanDetails.subscriptionStatus` (`incomplete` = pagamento não concluído). A pausa põe os fluxos em draft com `reason: LOCATION_PAUSED`
  (só esses estavam publicados: conferir a volta deles depois). Número e encaminhamento podem estar certos. Despausar = cobrança (Frank/Ed), nunca por conta própria.
- **Triagem de chamadas do iPhone derruba IVR que toca celular** (Blissful 31/12): "record your name and reason for calling" atende a ligação →
  `dialCallStatus` completed → o próximo toque e o `missed call` nunca acontecem. Antes de pôr celular no IVR: dono em Settings > Apps > Phone >
  Screen Unknown Callers > Never + ligação de teste (a gravação está em `/conversations/messages/{id}/locations/{loc}/recording`). Desfazer = workflow em
  draft: `inboundCallService` continua apontando para ele, mas a linha toca o encaminhamento normal (Precision 17/11).
- IVR: gatilho `ivr_incoming_call` publicado liga o número ao workflow (`inboundCallService`). Com IVR,
  toda ligação de entrada vira "completed" → gatilhos de chamada perdida param; marcar `missed call`
  dentro do IVR (`scripts/pp_ivr.py`). Número externo em `ivr_connect_call.customNumbers`:
  `{country, phone (E.164), displayValue, isValid}`. Não ligar o IVR para um número que é do próprio
  IVR (loop): usar o número para onde a linha encaminhava.
- Horário no if/else: `conditionType: "date_time"`, `conditionSubType: "day_week"` (`"weekday"`/`"weekend"`) e
  `"quarter_hour"` (`"900"`, `"1700"` = HHMM, operadores `>=`/`<`), fuso da conta (Sunwave, `pp_poolheads_port.py`).
  IVR tocando usuários: `ivr_connect_call.users: [userId]` (toca os aparelhos do usuário; BluVantage).
- Templates (snippets): a leitura atrasa ~10-20 s depois do PUT (`pp_snippet_replace.py` espera).
- Texto próprio do cliente nas automações: `config/<cliente>_wording.json` + `scripts/pp_wording.py` (plan /
  `--test <inbox>` na Test Snapshot / `--apply`). Conta com esse config é pulada pelo `pp_mirror --apply`.
- Tirar contato de outros workflows: passo `remove_from_workflow` `{type: "remove_from_workflow", workflow_id: [ids]}`
  (testado). Mensagem recebida não dá para simular: `POST /conversations/messages/inbound` → 401 com o token Firebase.
- If/else por gatilho: `conditionType: "trigger"`, `conditionSubType: "trigger"`, `conditionOperator: "=="` (sem os
  dois o PUT dá 400 "missing its field/operator"), `conditionValue: <id do gatilho>` (Won Stage e
  Review Request ramificam assim pelas 3 etapas Won). Gatilho novo precisa de `workflowId`,
  `workflow_id`, `location_id`, `actions` no corpo — sem isso o PUT dá "Workflow not found".
- Usuário novo na sub-conta: `POST services /users/` `{companyId, firstName, lastName, email, type: "account", role,
  locationIds, permissions}` (sem `scopes`: 422; senha não obrigatória → primeiro acesso por "Forgot password" em
  app.poolprofits.com). Copiar `permissions` de um usuário existente com o mesmo papel. O `phone` vai na criação (o PUT depois recusa o token
  Firebase); `lastName` obrigatório. Apagar sub-conta: `DELETE services /locations/{id}?deleteTwilioAccount=true` (27/10).
- **A2P exige endereço igual ao IRS** (Pedro 15/12, doc do GHL): nome legal, EIN e endereço caractere por caractere como na CP 575/147C; GBP/site podem ter outro endereço. Westchase APROVADA 17/12 (carta da Christine); endereço público = 3903 Northdale Blvd #115W. Regras completas: `docs/a2p-automation.md` "Regra do IRS".
- **A2P / Business Profile / campanha por API interna** (10/11, `docs/a2p-automation.md`, `scripts/pp_a2p.py`): perfil A2P =
  `PUT services /locations/{id}` (`legalBusinessName`, `businessInformation`, `authorizedRepresentative`; padrão CONSUMER /
  CEO); campanha + encaminhamento = `backend /phone-system/twilio-accounts` (`campaignDetails`, `forwardingNumbers`);
  envio = `POST backend/isv_service /compliance/{companyId}/standard-registration/{loc}?brandType=standard` (pago). API oficial/Marketplace não tem nada disso.
- **A2P é AUTOMÁTICO: Pedro autorizou de forma permanente o envio pago (29/12: "é para deixar automático")**, 1º envio de conta de cliente,
  Pool Profits e Pool Duck, por `scripts/pp_a2p_auto.py`: carta do IRS chegou → `letter` (compara nome, EIN e endereço com o perfil) →
  `run` envia sozinho quando número, perfil, site e revisão do GHL estão ok. Não pedir clique nem "pode enviar". Reenvio de A2P recusado
  continua sendo decisão do Pedro. Travava porque a lista `config/a2p_irs_ok.json` estava vazia, a rodada só via contas de 30 dias da
  Pool Profits e o texto antigo dizia "só com OK do Pedro".
  31/12 (WP Pools): o `run` também arruma, em conta de qualquer idade, a página de privacidade do snapshot (`/privacy-policy-<n>` → `/privacy-policy`, senão
  404 e a operadora pode recusar) e os custom values Privacy/Terms vazios; o site vem do domínio ligado ao site do A2P, nunca do site principal do cliente.
  Permissão liberada pelo Pedro em 31/12 em `.claude/settings.json`: só `python3 scripts/pp_a2p_auto.py run` e o mesmo com `GHL_AGENCY=poolduck` na frente.
  Rodar EXATAMENTE assim, da raiz do repo, sozinho na chamada (sem `cd`, `timeout`, pipe ou `&&`), senão a regra não vale. Ainda barrado → uma linha no
  recap dizendo que falta a frase no prompt da rotina (só o Pedro edita); não pedir "pode enviar" de novo.
- **Dashboard padrão** (Pedro 10/11: o da SwimReady, da reunião): "Pool Profits Dashboard" (16 widgets) na Snapshot Pool Profits
  e como padrão em todas as contas de cliente (`scripts/pp_dashboard.py`; o `pp_new_account.py` faz nas novas). Copiar entre
  contas: `POST services /reporting/dashboards/{id}/duplicate {locationId, targetLocationId, title}` (a cópia vem privada) →
  `POST …/{novo}/permissions {locationId, permissionAccess, isPrivate: false}` → `POST …/{novo}/set-default {locationId}`
  (privado dá 403). Mudou o dashboard na Snapshot → apagar a cópia nas contas e rodar de novo (pula quem já tem o título).
- **Widgets do dashboard com integração** (11/11): Google Analytics guarda `externalDataConfig {email, accountId, propertyId}` no
  widget e a cópia (`duplicate`) **zera** isso → widget vazio até "Edit" na tela (o app preenche com o padrão de
  `GET services /reporting/external-google-analytics/integration-meta?locationId` → resolvedEmail/resolvedAccountId/property
  isDefault). Gravar pela API (`PUT /reporting/dashboards/{id}?locationId` com `activityBuffer.update`) dá sempre 409
  "outdated dashboard version" (qualquer `version`, até sem mudança) — não resolvido. Google Ads/Facebook/GBP não guardam
  config no widget (GBP: preferência `pageId`, ajustada pelo `pp_dashboard.py`). A conta GA4 "Pool Profits" guarda as
  propriedades de TODOS os clientes e a tela pré-seleciona a primeira (ex.: PoolTexx na Bahama Blue): sempre escolher a
  propriedade do próprio cliente (prompt da extensão: `docs/chrome-prompt-dashboards-ga.md`).
- **Gate de nota** (Frank 10/11): no Review Request o ramo "Low NPS" é só `NPS != 5` (antes `!= 5 e != 4`: o 4 ia para o
  Google) e começa com o SMS "SMS - Ask What Went Wrong" (template "NPS - Feedback Request (below 5)") antes do aviso à
  equipe (`scripts/pp_review_gate.py`). **Sem nota em 7 dias = sem link** (Ed 13/11, aplicado 16/11 em todas + Snapshot com
  `scripts/pp_review_noscore.py`: o Go To do ramo 5 apontava para os passos de link do timeout — os passos vão para o ramo 5,
  o timeout termina; testado com `--test`). **BluVantage e Orange Tree ficam com o Review Request próprio, sem gate** (Ed 8/12; trava no `pp_review_gate_insert.py`). Conta fora do modelo: `scripts/pp_fleet_check.py` (etapas, CONTENT do pp_mirror,
  gate, dashboard).
- **Espera relativa ao agendamento** (franquia Pool Duck 15/12; formato do "Appointment Confirmation/Reminders" da Snapshot): passo `wait`
  com `attributes {type: "appointment", appointmentStartAfter: {when: "before", type: "minutes", value: 1440, distributed: {days: 1…}},
  appointmentCondition: "skip"}` (sem `startAfter`); "skip" = se o momento já passou, pula as mensagens até a próxima espera (docs do GHL).
  Só funciona em fluxo com gatilho de agendamento. "Wait N days" comum conta da ENTRADA (lembrete "tomorrow" saiu depois do call).
- PUT de workflow recusa `parentKey` inconsistente ("next contains X but that node's parentKey is Y"): cada nó apontado por `next` precisa
  de `parentKey` = id de quem aponta (fluxo antigo editado na tela pode vir quebrado; `pdf_reminder_timing.py` acerta antes do PUT).
- Busca de contatos por usuário: filtro `{"field": "assigned_to", "operator": "eq", "value": <userId>}` (`assignedTo` → 422); mudar
  `PUT services /contacts/{id} {assignedTo}`; a busca defasa (2ª passada pega o resto).
- Schema JSON-LD de página de funil (`autoGenerateSchema`): fica no serviço `backend /schema-markup/schemas` (GET `/{id}?locationId`, POST
  `/save {locationId, ownerType: "funnel_page", ownerId, jsonLd, schemaMetadata}`), id em `versionHistory[0].schemaMarkupId`; gerado do
  texto antigo continua no HTML depois de reescrever a página (`ph_a2p_leak.py`).
- If/else por data (testado 24/11 na Test Snapshot): `conditionType date_time`, `conditionSubType "day_month"` ("24") e `"month"` **começa em 0** (novembro = "10"); feriado por data sem trocar nada depois (`scripts/ph_thanksgiving.py`).
- Google Lead Form na tela do CRM (Play + mapear) o Pedro já faz; nunca pedir de novo (24/11). Teste = Val (Google Ads) ou 1º lead real.
- Labs (`/labs/features`) não aceita o token Firebase ("Auth channel not supported"): ligar no painel.
- Tag usada em passo/gatilho/if-else **tem que existir na conta** (`POST backend /workflow/{loc}/tags/create
  {tag}`): o passo funciona, mas o construtor mostra "Referenced Tag does not exist" (Frank viu no Won
  Stage). `scripts/pp_tags_missing.py` acha e cria as que faltam.
- Pular spam/cliente num workflow: if/else com `contact_detail` / `tags` / `index-of-false` (uma condição
  por tag) envolvendo a cadeia, em vez de filtro de gatilho (vale para qualquer gatilho; testado).
  Mid-chain: `parent` = branch que contém, `parentKey` = passo anterior (`scripts/pp_lead_alerts.py`).
- Importar contatos: `POST services /contacts/upsert` (casa por telefone/e-mail) **sem `tags`** — com tags ele SUBSTITUI
  as do contato existente; somar depois com `POST /contacts/{id}/tags {tags}` (`ph_import_contacts.py`, 27/10).
- Pôr um contato num workflow publicado: `POST services /contacts/{id}/workflow/{wid}` com `{}`.
  O SMS de "internal notification" aparece na conversa do telefone do usuário (status delivered).
- Submissões de form: `GET services /forms/submissions?locationId&startAt&endAt` (`others` traz os
  campos e a página de origem). Aviso por e-mail do form: `formData.emailNotifications`. Mostrar a
  submissão na conversa: `formData.form.showSubmissionInConversationsFeed = true` (POST do form).
- Agendar envio: passo `wait` `{type: "time", startAfter: {type: "minutes", value: 1, when: "after"},
  window: {condition: "when", days: [<0 = domingo>], start: "09:00", end: "09:30"}, windowCondition:
  {field: "", operator: "", value: ""}}` segura o contato até a janela abrir (fuso da conta) e solta no
  início dela (testado). Campanha agendada = publicar + marcar agora (`pp_sms_campaign.py`).
  Drip depois da espera: passo `drip` `{batchSize, interval: {timeUnit: "minutes", value}}` solta em lotes
  a partir da abertura da janela. Editar o workflow publicado vale para quem já está parado na espera
  (testado; manter o id do passo de espera).
- Google Lead Form nativo: gatilho `google_lead_form_submitted` (`masterType: "internal"`), condição
  `{field: "adAccountId", operator: "==", value: <location.googleAdwordsId>, id: "adAccountId", type: "select"}`
  (+ opcional `formId` `is-any-of`; não há endpoint conhecido para listar os forms). Conta ligada pelo app novo "Google
  Lead Ads" fica com `googleAdwordsId` vazio: gatilho sem condição é aceito (LWR, 27/10). O lead só entra se o form
  estiver mapeado e **Active** em Settings → Integrations → Google Ads (botão Play/Map Fields); teste =
  Google Ads → campanha → Lead form → Edit → abrir o form → **Send Data** (help.gohighlevel.com 48001180147).
- Conversões do Google Ads da conta (as do dropdown do passo "Add to Google Ads"): `GET services
  /ad-publishing/google/conversions?locationId` → `[{conversion_action_id, conversion_name, conversion_source}]`. Passo
  `google_adword` `{conversion_name, conversion_type: <nome>, conversion_action_id, currency, conversion_value,
  customMapping: {gclid: "{{contact.attributionSource.gclid}}"}, isCustomMappingEnabled: true}` (`nx_ads_conversions.py`,
  03/11). Log de execução não tem endpoint conhecido: conferir no Google Ads (upload offline leva até ~24 h).
- Review gate (NPS) em qualquer conta, até de outra agência: `pd_lwr_nps_gate.py` (modelos `config/nps_form.json`,
  `config/nps_gate_steps.json`). Espera por condição com saída por tempo = passo `wait` com **`cat: "multi-path"` no
  nó** (não só nos atributos) + 2 nós `transition` (wait_condition / wait_timeout); sem isso o PUT dá 400
  "Transition parent … is not a multi-path action". Contato com nota: `PUT services /contacts/{id}
  {customFields: [{id, field_value}]}` dispara a espera.
- Ligação por IVR: a mensagem (type 24) tem `to` = nome da conta; o número discado está em
  `meta.ivr[<callSid>].to`. Gatilho `call_status` com `inbound_number` dispara mesmo com IVR (BluVantage).
  `meta.callStatusTriggerFired` lista os gatilhos que a ligação disparou (dá a linha quando há workflow por linha).
- Arquivo na biblioteca de mídia (ex.: MP3 de caixa postal): `POST services /medias/files/` `{name, contentType, parentId:
  "", altType: "location", altId, size}` → `{url (assinada), aknId}`; `PUT` do arquivo nessa URL com o Content-Type;
  `POST services /medias/files/verify {altId, altType, id: aknId}` → URL pública `assets.cdn.filesafe.space/…`
  (`/medias/upload-file` recusa o token Firebase). IVR tocando áudio: `sayPlayAttributes` com `widgetType: "play"` e
  `audioUrl` (Poolheads, 22/10).
- Widgets de chat da conta: `GET services /chat-widget/{loc}` → `chatWidgets[{_id, name, default}]` (gatilho `customer_reply` com
  `message.chatWidgetId`; Orange Tree 26/11: o achado "widget inexistente" era falso).
- Funis/sites: `GET services /funnels/funnel/list?locationId` (passos com `pages[]`); print de qualquer página sem login
  pelo preview `https://app.gohighlevel.com/v2/preview/<pageId>` (Chromium headless `--screenshot`).
- **Seções globais do funil** (nav, depoimentos, FAQ, rodapé com `isGlobal: true`; Poolheads 15/12): o site no ar monta essas seções do arquivo
  `globalSectionsUrl` do funil (`GET backend /funnels/funnel/fetch/{funnelId}`), NÃO da cópia dentro da página → mudar só a página
  não muda o que aparece. Gravar: `POST backend /funnels/builder/global-sections/{funnelId} {version: próxima (1→4, volta a 1), sectionData}`
  e regravar a cópia nas páginas (senão o próximo save no construtor volta o antigo). JSON-LD com `autoGenerateSchema`. `scripts/ph_a2p_leak.py`.
- Review Request de 13 contas (V9 carregado da conta de origem) lia a nota pelo id `ZIN3A1XVj7dvVTyCL3qX`, campo que a
  conta não tem: a espera nunca via a nota (todo mundo recebia o link do Google, a equipe nunca era avisada). Corrigido
  22/10 com `pp_review_fix.py` (id → NPS Score da conta; também link de review de outro lugar → place da conta).
  `pp_audit` agora acusa condição em campo inexistente.
- If/else por gatilho copiado de outro workflow guarda os ids dos gatilhos da origem → nenhum ramo bate (18 workflows,
  corrigido 23/10 com `pp_trigger_ref_fix.py`). O GET do workflow não traz os gatilhos: `Agency.triggers(loc, wid)`.
- If/else `contact_detail` com `has_value`: campo vazio cai no ramo else (testado 22/10). O "First Request?" do Review
  Request do V9 usa `has_value` no NPS Score → cliente sem nota sai do workflow sem pedido de nota/review (todas as contas).
- Criar sub-conta com o snapshot pela API: `POST services /locations/` com `snapshotId` (V9 = `9VNEhnNSa4hENGbfSdng`; o
  `/snapshots` recusa o token, mas a criação aceita o id) — carrega em ~1 min (Pools of Perfection 13/11).
- Onboarding de cliente: survey `efErcbOr4GAKXzZ28J4S` na sub-conta "Pool Profits" (`GET services
  /surveys/submissions?locationId`); cria a sub-conta em **America/Sao_Paulo** — corrigir o fuso
  (`PUT services /locations/{id} {timezone}`; `pp_timezone_fix.py`) e conferir custom values (`pp_onboarding_fill.py`).
- Tags de origem: `pp_source_audit.py` (contatos sem tag / leads sem origem, por linha) e `pp_source_tags.py`.
- **"Contato novo?" no workflow** (testado 11/12, Pool Palooza): o if/else não tem condição de data de criação → passo `datetime_formatter` `compare_dates` com `{{contact.dateAdded}}` vs `current_date` e depois if/else `conditionType "datetime_formatter"`, `conditionSubType "N.days"` (N = `stepIndex` do formatter, que conta por tipo de passo), `"<" "1"` = janela de 24 h (dias truncados). `{{contact.date_added}}` sai vazio; a API não cria contato com `dateAdded` antigo (422). `scripts/pal_call_cards.py` (`gate()`).
- Teste de agenda com SMS para o celular do Pedro (+55): o telefone dele já existe em várias contas (contas sem duplicado → 400 "does not allow duplicated contacts" com `meta.contactId`): usar o contato existente e NÃO apagá-lo (`ph_leak_calendar.py test --phone`).
- Gatilho "Note Added" = `type: note_add` (testado 23/11; `contact_note_added`/`note_added` são aceitos mas não testados) e `{{note.body}}` traz o texto da nota (copiar para um campo e ramificar no if/else). Notas da integração Skimmer começam com o evento (`WorkOrderFinished`, `InvoicePaid`, `CustomerMarkedPastDue`…): `docs/pool-keepers-skimmer-plan.md`.
- E-mail interno de lead: `internal_notification` `{type: "email", email: {userType: "custom_email", to,
  subject, html}}`, um passo por endereço; merge de campo customizado (`{{contact.<fieldKey>}}`) sai
  preenchido (testado). Não fica registrado nas conversas — conferir na caixa (`pp_lead_email.py test`).
  **Cria um contato sem tag com o e-mail do destinatário na conta** (3/12: 9 contas tinham "pedro@poolprofits.com" de testes
  com `--to`; apagados com backup) → todo teste com aviso para o meu e-mail apaga também esse contato no fim.

## Outra agência: Pool Duck

- Tokens das outras agências nas variáveis do ambiente (04/11): `POOLDUCK_` / `BURCHTECH_` / `POOLHEADS_OLD_FIREBASE_REFRESH_TOKEN`;
  rodar com `GHL_AGENCY=poolduck|burchtech|poolheads_old` (o `load_dotenv` troca o token e o `GHL_DUMP_DIR`). Os arquivos
  `.env` do scratchpad continuam valendo enquanto existirem.

- Token Firebase próprio, **fora do repo** (arquivo de env carregado com `set -a; . <arquivo>`); o
  cache de token é por refresh token (`.token-cache-<hash>.json`), então as duas agências não se
  misturam. `GHL_DUMP_DIR=dump/poolduck` mantém os dumps fora do alcance dos scripts `pp_*`.
- Scripts `pd_*` (Lakewood Ranch); registro e pendências em `docs/poolduck-lakewood-ranch.md`,
  incluindo a API de funis (clone entre sub-contas, salvar página com `pageType: "live"`).

## Outra agência: BurchTech (GHL do Bill Burch)

- my.burchtech.app, company `syjenoyGz1jZ3ndDPkCm`; token em `burchtech.env` no scratchpad (fora do repo, já traz
  `GHL_DUMP_DIR=dump/burchtech`). Sub-contas: **Bluewater Brokerage** (`bw_forms.py`, `docs/bluewater-form-mapping.md`)
  e **The Pool Keepers** — conta viva do cliente (1.100+ contatos, fluxos próprios publicados): nunca `pp_mirror --full`
  nem `pp_e2e` ali; tudo que for nosso entra em draft e a publicação é combinada.
- Site da Bluewater (WordPress): nós ligamos o site ao GHL, não o web dev (Pedro, 20/10: somos o tech lead). Snippet
  `site/bluewater/bwb-ghl.php` via Code Snippets (`bw_site.py`, Application Password em `bluewater-wp.env` fora do repo);
  roda depois do que o site já faz (e-mail ao Bill, endpoint `bwb/v1` do Vik intocado).

