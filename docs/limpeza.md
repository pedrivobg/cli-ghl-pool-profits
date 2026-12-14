# "limpeza" (Pedro 4/12)

Sempre que o Pedro escrever **limpeza**: revisar literalmente tudo, fazer o que dá, limpar e só então mandar a ele o que
realmente precisa dele (depois de tentar de verdade, várias vezes, por outros caminhos).

1. **Gmail** (pedro@poolprofits.com): toda a caixa de entrada não lida + os threads [Aprovar]/[Passo seu]/[Pool Profits] dos
   últimos 14 dias. Para cada um: já foi feito/respondido? (ledger, log, Enviados, estado ao vivo). Feito → marcar lido.
   Pendente e eu consigo → fazer agora, testar, responder. Promoção/notificação sem ação → lido. Teste ZZ → lixeira.
2. **Basecamp**: não lidas (n8n bc-unreads; sem o conector → `get_my_notifications` em páginas pequenas / e-mails do
   Basecamp no Gmail). Responder o que é meu, marcar lido.
3. **ClickUp**: `cu_mark_read.py --sweep` + `--list`; tarefas do Pedro abertas: vencidas, sem data, sem estimativa, feitas e
   não fechadas → resolver/comentar/datar/fechar. DMs e threads com Frank/Val/Ed sem resposta.
4. **Ledger n8n** (`wb0SlsU03MQ4xdgv`): `needs_pedro`/`sent_to_claude` sem `done` → fechar ou fazer.
5. **docs/TODO.md**: tirar tudo que está feito (conferido ao vivo), juntar duplicados, atualizar o passo que sobra, datas.
6. **Backups / testes**: contatos/cards/workflows "ZZ TEST" e contatos de teste (ex.: pedro@poolprofits.com sem tag) nas
   contas → apagar com backup. `backup/` e `reports/` ficam (dados de cliente, gitignored).
7. **Recap** ao Pedro — **num e-mail só** (Pedro 14/12: "reúne em um email só"): um e-mail novo "[Passo seu] Limpeza <data> – tudo que é seu num e-mail só" com o que fiz, o que está com outros e a lista numerada do que é dele; os [Passo seu] do dia que entraram na lista são marcados lidos; ele responde "N feito" no mesmo thread. Mais um resumo curto no chat. Recap original: (em português, curto): o que fiz, o que ficou com outras pessoas, e por último a lista numerada do que
   é só dele (com a prova de que tentei antes).
8. Log + commit + push.

## Aprovação pendente não para o trabalho (Pedro 4/12)
O Pedro deixa tudo em aprovação automática; se mesmo assim aparecer um pedido de aprovação (ou uma chamada for negada /
expirar), **não fico parado esperando**: anoto o passo em `docs/TODO.md` ("pendente de aprovação: <o quê>, <comando>"),
sigo com o resto e tento de novo no fim ou na próxima rodada. Em 3/12 a sessão ficou ~15 h parada esperando um clique.
