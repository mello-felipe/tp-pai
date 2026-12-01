# Execução manual: botão Executar e ▶ por nó

## Intenção
Hoje o fluxo roda sozinho a cada edição (`useWorkflowSync` → `PUT /workflow` → `evaluate()`).
O usuário quer controlar quando executar: um botão "Executar" para o fluxo inteiro e um ▶ em cada nó.

## Objetivos
1. Botão "Executar" flutuando no canvas, centralizado, perto da borda inferior; roda o fluxo inteiro.
2. Botão ▶ no canto superior esquerdo de cada nó; reexecuta só aquele nó.
   - Se o fluxo nunca rodou, executa tudo a montante do nó e para nele.
3. Editar não executa. Resultados antigos continuam visíveis, e nós desatualizados são marcados.
4. Cores da borda do nó: vermelho = erro, laranja = desatualizado, verde = sucesso, sem cor = nunca rodou.
   Prioridade: erro > desatualizado > sucesso.

## Não objetivos
- Execução assíncrona, progresso ou cancelamento de execuções longas.
- Executar vários nós selecionados; atalho de teclado.

## Abordagem escolhida (A: backend decide)
Alternativa descartada (B): rastrear "sujo" no frontend. Duplicaria em TypeScript a lógica de dependências
do backend e poderia divergir dela.

### Backend
- `Graph.evaluate()` continua executando tudo. O `Workspace.sync()` deixa de chamar `evaluate()`:
  só ajusta nós, valores e ligações e devolve o estado.
- Estado de cada nó ganha `stale: bool`, calculado sem executar. Um nó está desatualizado se:
  - nunca rodou com sucesso (`_memo is None`), ou
  - seus parâmetros diferem dos do `_memo`, ou
  - as entradas atuais (objetos das saídas dos nós a montante) não são os mesmos do `_memo`, ou
  - algum nó a montante está desatualizado.

  Um nó com erro fica sem `_memo` e, por isso, desatualizado; o front mostra o vermelho por prioridade.
- O estado do nó também ganha `ran: bool` (já executou ao menos uma vez), e a resposta ganha `revision`
  (contador crescente; o front ignora respostas mais antigas que a já aplicada).
- Novos endpoints, ambos com o fluxo inteiro no corpo (sincronizam e executam na mesma operação, sem
  corrida com o debounce):
  - `POST /api/run`: `evaluate()` no fluxo inteiro; devolve o mesmo formato do `PUT /workflow`.
  - `POST /api/nodes/{nid}/run`: executa um nó (regras abaixo); devolve o mesmo formato. 404 se o nó não existir.
- Execução de um nó:
  - Os nós a montante que nunca rodaram (sem `last_outputs` e sem erro) executam antes, em ordem topológica.
  - Os demais a montante são usados como estão. Um nó a montante editado e laranja **não** é atualizado.
  - O nó alvo sempre reexecuta, ignorando o `_memo` (novo `Node.run(inputs, force=True)`).
  - Os nós a jusante ficam desatualizados sozinhos, porque a saída do alvo passa a ser outro objeto.

### Frontend
- `useWorkflowSync` continua enviando o fluxo com debounce, mas o backend só sincroniza, e o resultado
  (incluindo `stale`) atualiza o store. Os resultados antigos (miniaturas, status) ficam.
- `client.ts`: `runWorkflow()` e `runNode(id)`.
- `Canvas`: botão flutuante "Executar" (embaixo, centralizado). Fica desabilitado enquanto executa.
- `PseNodeView`: botão ▶ no canto superior esquerdo (`nodrag`); classes CSS `failed`, `stale`, `ok`.
- Erros de execução continuam aparecendo no próprio nó; falha de rede aparece na mensagem global já existente.

## Decisões do builder
- Nó que nunca rodou fica sem cor: o laranja exige `ran && stale`. Chamada minha.
- O nó "Salvar" e seus botões de ação (`trigger`) não mudam.

## Testes
- Python: cálculo de `stale` (parâmetro, ligação, propagação a jusante); ▶ com fluxo nunca rodado (roda a
  montante e para); ▶ não atualiza a montante editada; `force` reexecuta mesmo com memo válido;
  `sync` não executa; `POST /run`.
- Frontend (vitest): lógica de classe de cor (erro > desatualizado > sucesso > nenhuma); store/cliente conforme couber.
