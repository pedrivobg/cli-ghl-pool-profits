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

## Versão de celular (24/12, tarefa 1k5hqkfgudv)
`mobile/`: mesmo roteiro em tela de iPhone 14 Pro (393x852 @2x) dentro de moldura sobre o gradiente da marca, vídeo vertical
1080x1920, 2:18. `run.sh` renomeia a conta para "Demo Pool Service" e volta "Test Snapshot" no EXIT (+ reset_sarah); depois
`build_m.py <pasta>`. Login: o pw.txt antigo se perdeu → "Forgot password" do Demo Owner (senha nova só no pw.txt da pasta de trabalho).
Test Snapshot sem número: a caixa de SMS não aceita texto (só destaque "Reply right from your phone"). Drive:
https://drive.google.com/file/d/1Z5Wu4jTMVgebyX62ZQhSFmor14pdmZOS/view (link público, 5,6 MB).
