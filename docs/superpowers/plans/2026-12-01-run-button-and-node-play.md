# Execução manual (botão Executar e ▶ por nó) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** O fluxo só executa por clique (botão "Executar" flutuante ou ▶ no nó); editar apenas marca nós como desatualizados.

**Architecture:** O backend decide o que está desatualizado (`Graph.stale_nodes`, a partir do `_memo` de cada `Node`). `PUT /workflow` só sincroniza. Dois endpoints novos (`POST /api/run`, `POST /api/nodes/{nid}/run`) recebem o fluxo inteiro no corpo, sincronizam e executam na mesma operação (sem corrida com o debounce). O frontend colore o nó pelo estado devolvido.

**Tech Stack:** Python 3 + FastAPI + pytest (`tests/`); React + TypeScript + zustand + @xyflow/react + vitest (`frontend/`).

**Spec:** `docs/superpowers/specs/2026-12-01-run-button-and-node-play-design.md`

## Global Constraints

- Cores da borda: vermelho = erro, laranja = desatualizado, verde = sucesso, sem cor = nunca rodou. Prioridade: erro > desatualizado > sucesso.
- Resultados antigos (miniaturas, status) continuam visíveis ao editar.
- ▶ sempre reexecuta o nó (ignora o `_memo`); executa antes só os nós a montante que nunca rodaram (`ran == False`); não atualiza um nó a montante editado (laranja).
- Botão "Executar": centralizado, perto da borda inferior do canvas. ▶: canto superior esquerdo do nó.
- Textos de interface e comentários em português, como no resto do projeto.
- Commits sem linhas de coautoria/assinatura de IA (regra do usuário). Rodar testes: `python -m pytest tests -q` e `cd frontend && npm test && npm run typecheck`.

## Review Focus

- Clique em Executar logo após editar (antes do debounce de 150 ms disparar): a execução deve usar o fluxo atual. Coberto pelo corpo `WorkflowIn` nos endpoints de execução (Task 2).
- Resposta antiga chegando depois de uma nova (sync lento x execução): o store ignora resultados com `revision` menor (Task 3).
- `rejected_links` não pode sumir nas respostas de execução (Task 2).
- ▶ em nó cuja entrada não está ligada ou cujo nó a montante deu erro: mostra o erro no nó, não quebra (Task 1).
- Botão Salvar (action) clicado antes de qualquer execução: devolve erro no nó, não 500 (Task 2).

---

### Task 1: Núcleo — `force`, `ran`, `stale_nodes`, `run_node`

**Files:**
- Modify: `pse/core/node.py` (classe `Node`)
- Modify: `pse/core/graph.py`
- Test: `tests/test_graph.py`

**Interfaces:**
- Produces:
  - `Node.ran: bool` — `True` depois da primeira chamada a `run` (mesmo com erro).
  - `Node.is_current(inputs: dict[str, Any]) -> bool` — `_memo` existe, parâmetros iguais e cada entrada é o mesmo objeto (`is`).
  - `Node.run(inputs: dict[str, Any], force: bool = False) -> None` — `force=True` ignora o `_memo`.
  - `Graph.stale_nodes() -> set[NodeId]` — nó fora de `is_current` (com as entradas atuais vindas de `last_outputs` dos vizinhos) ou com algum nó a montante desatualizado.
  - `Graph.run_node(nid: NodeId) -> None` — para cada ancestral com `ran == False`, em ordem topológica, `run`; depois `run(force=True)` no alvo. Ancestrais que já rodaram são usados como estão.
  - `Graph._inputs_for(nid: NodeId) -> dict[str, Any]` — extraído de `evaluate`, que passa a usá-lo.

- [ ] **Step 1: Commit dos documentos** — `git add docs/superpowers && git commit -m "docs: spec e plano da execução manual"`.

- [ ] **Step 2: Escrever os testes em `tests/test_graph.py`** (usar `make`, `SOURCE`, `PASS`, e um contador de chamadas via `execute` com lista de efeito colateral):
  - `test_stale_before_any_run`: grafo `SOURCE → PASS`, sem `evaluate`: `stale_nodes() == {s, p}` e `ran` é `False` nos dois.
  - `test_not_stale_after_evaluate`: após `evaluate()`, `stale_nodes() == set()` e `ran` é `True`.
  - `test_param_change_marks_node_and_downstream_stale`: nó com `Param("v","V","int",1,0,9)`; muda `values["v"]` → ele e o `PASS` ligado a ele ficam em `stale_nodes()`; um nó irmão sem ligação não.
  - `test_unlinking_marks_downstream_stale`: após `g.disconnect(link)` o destino fica desatualizado.
  - `test_run_node_forces_rerun_and_stales_downstream`: execute com contador; `evaluate()`; `run_node(meio)` incrementa o contador do meio em 1 e dos outros em 0; depois o nó a jusante está em `stale_nodes()` e o do meio não.
  - `test_run_node_runs_never_run_ancestors_and_stops`: `A → B → C`, nada executado; `run_node(B)`: A e B têm `ran`, C não (contador de C = 0).
  - `test_run_node_keeps_edited_ancestor_as_is`: `A → B`, `evaluate()`, muda param de A, `run_node(B)`: contador de A não muda e A continua em `stale_nodes()`.
  - `test_run_node_with_unlinked_input_reports_error`: `run_node` num `SUB` sem ligações: `g.nodes[d].error` preenchido, sem exceção.

- [ ] **Step 3: Rodar** `python -m pytest tests/test_graph.py -q` — esperado: FAIL (atributos inexistentes).

- [ ] **Step 4: Implementar** conforme Interfaces. `Node.run` passa a usar `is_current` no lugar do teste inline do memo e seta `self.ran = True` ao executar. `Graph.stale_nodes` percorre `topological_order()` mantendo o conjunto parcial. `Graph.run_node` calcula os ancestrais por busca reversa em `self.links` (existe `_reaches` como referência de estilo).

- [ ] **Step 5: Rodar** `python -m pytest tests -q` — esperado: `tests/test_graph.py` PASS; outros arquivos ainda passam (nada mudou na API).

- [ ] **Step 6: Commit** — `git add pse/core tests/test_graph.py && git commit -m "feat: execução forçada de um nó e cálculo de nós desatualizados"`.

---

### Task 2: Workspace e API

**Files:**
- Modify: `pse/api/workspace.py`, `pse/api/app.py`
- Test: `tests/test_workspace.py`, `tests/test_api.py` (atualizar os existentes que dependiam do `sync` executar)

**Interfaces:**
- Consumes: `Graph.stale_nodes`, `Graph.run_node`, `Graph.evaluate`, `Node.ran` (Task 1).
- Produces:
  - `Workspace.sync(wf: WorkflowIn) -> dict` — **não executa mais**. Devolve `{"nodes", "rejected_links", "revision"}`.
  - `Workspace.run(wf: WorkflowIn, nid: str | None = None) -> dict` — sincroniza e, com o lock mantido, executa o fluxo inteiro (`nid is None`) ou `Graph.run_node(nid)`. Mesmo formato de resposta. `KeyError` se `nid` não está no fluxo.
  - Estado de cada nó ganha `"stale": bool` e `"ran": bool` (também no retorno de `trigger`).
  - `revision: int` — contador crescente do Workspace, incrementado a cada resposta de `sync`/`run`.
  - `rejected_links` da última sincronização é guardada e devolvida também em `run`.
  - `POST /api/run` e `POST /api/nodes/{nid}/run`, ambos com corpo `WorkflowIn`; 422 em `WorkflowError`; 404 em `KeyError`.

- [ ] **Step 1: Atualizar testes existentes.** Em `tests/test_workspace.py` e `tests/test_api.py`, onde o teste espera imagens/erros depois de `sync`/`PUT /workflow`, trocar por `ws.run(...)` / `POST /api/run` com o mesmo corpo (ex.: `test_sync_runs_flow_and_reports_images`, `test_version_changes_only_when_image_changes`, `test_missing_input_reports_error_and_no_image`, `test_workflow_runs_and_serves_pngs`, `test_action_saves_png`). Os testes de rejeição de ligações, validação e remoção de nós continuam com `sync`.

- [ ] **Step 2: Escrever testes novos** (usar `wf`, `CHAIN`, `LINK`, `ws` de `test_workspace.py`):
  - `test_sync_does_not_execute`: `ws.sync(wf(CHAIN, [LINK]))` → `nodes["i"]["ran"] is False`, `outputs["img"] is None`, `stale is True`.
  - `test_run_executes_and_clears_stale`: `ws.run(...)` → `stale is False` e `ran is True` nos dois.
  - `test_edit_after_run_marks_stale_and_keeps_old_image`: após `run`, `sync` com `v=20` → `s` e `i` com `stale True`, `ran True`, `outputs["img"]` ainda não nulo e `ws.image("i", OUT+"img")` ainda igual a 245.
  - `test_run_uses_payload_not_previous_sync` (Review Focus 1): sem `sync` prévio, `ws.run(wf([("s","source",{"v":20}), CHAIN[1]],[LINK]))` → imagem de `i` == 235.
  - `test_run_keeps_rejected_links` (Review Focus 3): `sync` com uma ligação duplicada na mesma entrada → `rejected_links` não vazio; o `run` seguinte com o mesmo fluxo devolve a mesma lista.
  - `test_run_node_stops_at_target`: `ws.run(wf(CHAIN,[LINK]), "s")` → `s["ran"]` True, `i["ran"]` False.
  - `test_run_node_unknown_raises_key_error`.
  - `test_revision_increases`: três chamadas, revisões estritamente crescentes.
  - Em `tests/test_api.py`: `test_run_endpoints` (`POST /api/run` e `POST /api/nodes/{nid}/run` com `flow(png)` devolvem estado; id desconhecido → 404; tipo desconhecido → 422) e `test_action_before_any_run_reports_error` (Review Focus 5: `PUT /workflow` sem executar e depois `POST .../actions/save` → 200 com `error` preenchido, usando `flow(png, str(tmp_path))` como em `test_action_saves_png`).

- [ ] **Step 3: Rodar** `python -m pytest tests -q` — esperado: FAIL nos novos e nos atualizados.

- [ ] **Step 4: Implementar** em `workspace.py`: `sync` e `run` compartilham `_apply(wf)` (nós + ligações, guarda `self._rejected`) e `_response()` (calcula `stale = self.graph.stale_nodes()` uma vez, monta `nodes` com `_state(nid, stale)`, soma `revision`). `_state` ganha o parâmetro `stale: set` e os campos `stale`/`ran`; `trigger` calcula o conjunto. Em `app.py` registrar as duas rotas no `api` router chamando `workspace.run(wf)` e `workspace.run(wf, nid)`.

- [ ] **Step 5: Rodar** `python -m pytest tests -q` — esperado: tudo PASS.

- [ ] **Step 6: Commit** — `git add pse tests && git commit -m "feat: endpoints de execução e estado desatualizado na API"`.

---

### Task 3: Frontend — dados, estado e cores

**Files:**
- Modify: `frontend/src/types.ts`, `frontend/src/api/client.ts`, `frontend/src/store/workflow.ts`, `frontend/src/hooks/useWorkflowSync.ts`
- Create: `frontend/src/lib/nodeStatus.ts`
- Test: `frontend/src/lib/nodeStatus.test.ts`, `frontend/src/store/workflow.test.ts`

**Interfaces:**
- Consumes: respostas da Task 2 (`stale`, `ran` por nó; `revision` no resultado).
- Produces:
  - `types.ts`: `NodeResult` ganha `stale: boolean; ran: boolean`; `WorkflowResult` ganha `revision: number`.
  - `client.ts`: `runWorkflow(payload: WorkflowPayload): Promise<WorkflowResult>` (`POST /run`) e `runNode(nodeId: string, payload: WorkflowPayload): Promise<WorkflowResult>` (`POST /nodes/{id}/run`).
  - `lib/nodeStatus.ts`: `type NodeStatus = "idle" | "ok" | "stale" | "error"` e `nodeStatus(result: NodeResult | undefined): NodeStatus` — `error` se `result.error`; senão `idle` se `!result.ran`; senão `stale` se `result.stale`; senão `ok`.
  - Store: `running: boolean`, `runError: string | null`, `revision: number`, `execute(nodeId?: string): Promise<void>`. `execute` marca `running`, chama `runNode`/`runWorkflow` com `toPayload(nodes, edges)`, aplica `setResults` e guarda a mensagem em `runError` se falhar. `setResults(result)` ignora `result.revision < revision` (Review Focus 2) e, caso contrário, guarda a nova `revision`.

- [ ] **Step 1: Testes.** `nodeStatus.test.ts`: `undefined → idle`; `{ran:false}` → `idle`; `{ran:true, stale:false}` → `ok`; `{ran:true, stale:true}` → `stale`; `{error:"x", ran:true, stale:true}` → `error`. Em `workflow.test.ts`, seguindo o estilo do arquivo: `setResults` com `revision` 2 e depois 1 mantém o resultado da revisão 2; `execute` com `fetch` mockado (`vi.stubGlobal`) chama `/api/run` sem id e `/api/nodes/<id>/run` com id, define `running` como `true` durante e `false` depois, e preenche `runError` com a mensagem do `detail` num 422.

- [ ] **Step 2: Rodar** `cd frontend && npm test` — esperado: FAIL.

- [ ] **Step 3: Implementar** conforme Interfaces. Corrigir fixtures de `NodeResult` que o `npm run typecheck` apontar. Em `useWorkflowSync.ts` trocar a mensagem de erro para "Erro ao sincronizar o fluxo: …".

- [ ] **Step 4: Rodar** `npm test && npm run typecheck` — esperado: PASS.

- [ ] **Step 5: Commit** — `git add frontend && git commit -m "feat: estado de execução manual e status dos nós no frontend"`.

---

### Task 4: Frontend — botões, cores e documentação

**Files:**
- Modify: `frontend/src/components/Canvas.tsx`, `frontend/src/components/PseNodeView.tsx`, `frontend/src/App.tsx`, `frontend/src/index.css`
- Modify: `README.md` ("Comportamento"), `MANUAL.md` (passo 4), `DEVELOPMENT.md` (parágrafo do fluxo e da API)

**Interfaces:**
- Consumes: `useWorkflow().execute`, `running`, `runError` e `nodeStatus` (Task 3).

- [ ] **Step 1: Botão "Executar".** Em `Canvas.tsx`, dentro do `<ReactFlow>`, `<Panel position="bottom-center">` com `<button className="run-button" disabled={running} onClick={() => execute()}>▶ Executar</button>` (`Panel` vem de `@xyflow/react`; texto "Executando…" enquanto `running`).

- [ ] **Step 2: ▶ no nó.** Em `PseNodeView.tsx`, dentro do `<header>`, antes do título, `<button type="button" className="node-play nodrag" title="Executar este bloco" disabled={running} onClick={() => execute(id)}>▶</button>`; `header` vira `display:flex` com `gap`. A classe do nó passa a incluir `nodeStatus(result)` (`idle` não adiciona classe); `failed` deixa de ser usado, substituído por `error`.

- [ ] **Step 3: CSS** em `index.css`: `--warn: #e08a1e` em `:root`; `.pse-node.error` já existe com outro sentido (nó de tipo desconhecido), então usar os nomes `.pse-node.status-error`, `.status-stale`, `.status-ok` com `border-color` `var(--error)`, `var(--warn)`, `var(--ok)` (substituir a regra `.pse-node.failed`); `.pse-node.selected` deve vir depois e continuar vencendo. Estilizar `.run-button` (destaque `--accent`, texto branco, raio, sombra) e `.node-play` (pequeno, sem borda, cursor pointer, `:disabled` esmaecido).

- [ ] **Step 4: Banner.** Em `App.tsx`, mostrar `error ?? runError` no banner existente.

- [ ] **Step 5: Documentação.** README: trocar o primeiro item de "Comportamento" por: o fluxo executa só ao clicar em **Executar** (ou no ▶ do bloco); editar marca blocos como desatualizados (laranja), erro vermelho, sucesso verde. MANUAL passo 4: parâmetros marcam os blocos afetados como desatualizados; clique em Executar. DEVELOPMENT: `PUT /api/workflow` só sincroniza; `POST /api/run` e `POST /api/nodes/{id}/run` executam; descrever `stale`/`ran`/`revision`.

- [ ] **Step 6: Verificação.** `cd frontend && npm test && npm run typecheck && npm run build`; `python -m pytest tests -q`. Depois, subir o app (skill `run`) e conferir no navegador: editar não executa e deixa laranja; Executar deixa verde; ▶ em nó do meio de um fluxo novo executa só até ele; erro fica vermelho; botão centralizado perto da borda inferior.

- [ ] **Step 7: Commit** — `git add -A && git commit -m "feat: botão Executar flutuante e botão ▶ por bloco"`.
