# Vídeo do CRM sem Loom (18/12)

Vídeo "Managing your leads in the Pool Profits CRM" (3:17, 1080p, voz neural grátis, legendas, destaques animados)
feito sem ninguém gravar: roteiro `docs/loom-crm-script.md` → `narration.json`.

Rodar numa pasta de trabalho FORA do repo (scratchpad), com estes arquivos copiados para lá:

1. Usuário demo na Test Snapshot (já existe: `Demo Owner`, `pedro+loomdemo@poolprofits.com`, id `zcxgZARwzMXKkPBWobVk`;
   senha só no `pw.txt` da pasta de trabalho, nunca no repo). Login: `node pwlogin.js` → espera o código OTP (chega no
   Gmail do Pedro, assunto "Login security code") em `otp.txt` → grava `state_demo.json`.
   O agency token não abre a tela (o "Login As" recusa o próprio usuário e usuário não ativado).
2. Leads demo: `python3 scripts/loom_demo.py seed` (Test Snapshot). Antes de gravar: renomear a conta para
   "Demo Pool Service" (`PUT /locations/{id} {name}`) e, depois, voltar para "Test Snapshot".
3. `python3 -I tts.py <pasta>`: narração por capítulo (edge-tts, voz `en-US-AndrewNeural`; o edge-tts precisa do
   `certifi.where` apontado para `/root/.ccr/ca-bundle.crt`, já no script) + tempo de cada palavra → `timing.json`.
   `{cue}` no texto marca o momento de cada destaque.
4. `node loginshot.js` (print da tela de login, espera 15 s) → `node record.js`: Chromium 1600x900 @1.2 (= 1920x1080),
   quadros nítidos por CDP screencast (o recordVideo do Playwright borra o texto), cursor/destaques/rótulos/cards por
   `overlay.js` (também esconde Pendo, balão de ajuda, "Learn about…" e troca "Test Snapshot" por "Demo Pool Service"
   na tela).
5. `python3 -I build.py <pasta>`: segmentos com voz (adelay, não itsoffset: senão a voz adianta 0,5 s por cena),
   legendas queimadas, fades → `crm-walkthrough.mp4`. Para o Drive (limite ~7 MB no conector):
   `ffmpeg -i crm-walkthrough.mp4 -c:v libx264 -preset veryslow -crf 30 -tune stillimage -c:a aac -b:a 96k crm-small.mp4`.
6. Depois: `python3 reset_sarah.py` (o arraste muda a Sarah de etapa) e `loom_demo.py cleanup` quando aprovado.

Voz sintética: o texto não diz "Pedro here" (cliente que já ouviu o Pedro em call estranharia outra voz com o nome dele).

## Versão celular (app Pool Profits)

Sessão local no Windows do Pedro + janela "Tela do telefone" (Vincular ao Celular). Funciona sem USB: ffmpeg gdigrab na área da janela; clique normal pega; deslize só com eventos reais de mouse (`mouse_event` com movimento absoluto). Janela o maior possível (522 px de largura borra em 1080) e `-draw_mouse 0`.

Edição 1080x1920: degradê azul, logo, título do capítulo, app numa moldura de ~700-760 px, destaques + etiquetas, legendas, cartões de abertura/fim. Cortar a barra de status e a de gesto. O app abre filtrado em leads abertos (Filters → Clear All mostra Won/Lost). Na Test Snapshot não mostrar as etapas ⛔ Not Qualified e ⭐ Current Customer (não são do modelo) nem o fim da lista de conversas.
