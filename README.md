# PSE-Image

*Problem-Solving Environment* para processamento de imagens (TP de Processamento
e Análise de Imagens, PUC Minas). O usuário monta fluxos de processamento
ligando blocos num canvas, sem programar, parametriza os blocos e vê o
resultado de cada etapa.

- **Interface:** web, em React + [React Flow](https://reactflow.dev) (`frontend/`).
- **Backend:** Python + FastAPI (`pse/api/`), que executa o grafo de blocos (`pse/core/`, `pse/nodes/`).

## Início rápido

Com Docker (Docker Compose; o primeiro build precisa de internet):

```bash
docker compose up --build      # abra http://localhost:5173; Ctrl+C e docker compose down para encerrar
```

Como usar cada bloco e exemplos com a base de imagens (`samples/`): **[MANUAL.md](MANUAL.md)**.

### Sem Docker (desenvolvimento)

Requisitos: [pyenv](https://github.com/pyenv/pyenv) (Python 3.12) e Node.js 20+.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
python -m pse.api --reload                 # terminal 1: backend em 127.0.0.1:8000 (hot reload)

cd frontend && npm ci && npm run dev       # terminal 2: abra http://localhost:5173
```

Passo a passo, testes, fluxo de git e problemas comuns: **[DEVELOPMENT.md](DEVELOPMENT.md)**.

## Documentação

| Arquivo | Para quê |
|---|---|
| [MANUAL.md](MANUAL.md) | Manual de utilização: executar com Docker, montar fluxos e usar cada bloco |
| [DEVELOPMENT.md](DEVELOPMENT.md) | Rodar, testar, contribuir, arquitetura, API e como estender os cards |
| [frontend/AGENTS.md](frontend/AGENTS.md) | Regras para agentes de IA (Claude Code, Codex...) que mexem **só** no frontend |

## Estrutura

```
pse/
  core/      NodeSpec/Param (esqueleto do nó), Node, Graph (execução em ordem topológica)
  nodes/     UM ARQUIVO POR NÓ, descoberto automaticamente e exibido na paleta
    _template.py     modelo para copiar (arquivos com "_" no início são ignorados)
    read_png.py      Ler PNG (imagem colorida, RGB)
    to_grayscale.py  Escala de Cinza
    display.py       Exibir (cinza ou RGB)
    save_png.py      Salvar PNG (cinza ou RGB)
    brilho_contraste.py  Brilho e Contraste (processamento pontual)
    complemento.py       Complemento (negativo)
    diferenca.py         Diferença |A − B| entre duas imagens
    convolucao.py        Convolução (máscara editável, máscaras conhecidas e mediana)
    limiarizacao.py      Limiarização (segmentação por limiar T)
    erosion.py           Erosão (elementos Cruz e Quadrado 15×15)
  api/       backend FastAPI: rotas, validação, workspace (grafo persistente), upload
frontend/    React + Vite + React Flow + zustand
  src/
    api/          chamadas HTTP ao backend
    components/   paleta, canvas, card do bloco (PseNodeView) e widgets de parâmetro
    hooks/        sincronização do fluxo com o backend
    lib/          funções puras (com testes)
    store/        estado do fluxo (zustand)
tests/       testes do backend: grafo, contrato dos nós, API, workspace
samples/     base de imagens de teste (geradas por scripts/generate_samples.py)
img/         destino padrão do Salvar PNG
docker-compose.yml   execução com Docker (backend: Dockerfile.backend, frontend: frontend/Dockerfile)
main.py      ponto de entrada do backend; build.py gera com ele um executável PyInstaller
             só do backend (a entrega usa o Docker)
```

## Criando um nó

Copie `pse/nodes/_template.py` para `pse/nodes/<nome>.py` (snake_case: o Python
não importa nomes com hífen). Todo nó tem o mesmo esqueleto, em duas partes:

```python
# ===== DEFINIÇÃO (como a "description" de um nó do n8n) =====
NODE = NodeSpec(
    title="Limiarização",
    category="Segmentação",           # vira uma seção na paleta
    description="Tooltip da paleta.",
    inputs=("imagem",),
    outputs=("binária", "máscara"),   # quantas saídas quiser
    params=(Param("t", "Limiar", "int", 128, 0, 255),),
)

# ===== EXECUÇÃO (como o execute.ts do n8n): o algoritmo fica aqui =====
def execute(inputs: dict, params: dict) -> dict:
    img = require_gray(inputs, "imagem")  # uint8 2D; mostra erro no nó se
                                          # desconectada ou colorida
    ...
    return {"binária": a, "máscara": b}
```

Não precisa registrar nada nem mexer no frontend: o arquivo aparece na paleta
e o card é montado a partir do `NodeSpec`. Rode `pytest`: o teste de contrato
valida o esqueleto de todo nó.

Imagens: cinza = `(altura, largura)`, colorida = `(altura, largura, 3)`, sempre
`uint8`. Os nós de processamento devem usar `require_gray` (o TP trabalha em tons
de cinza); para aceitar as duas, use `require_image`.

Regra do TP: nada de métodos prontos (OpenCV, `scipy.ndimage`, `PIL.ImageFilter`...).
Pillow só para ler/gravar PNG. Exceção combinada: a Erosão usa `cv2.threshold`
(Otsu) só para binarizar a entrada; a erosão em si é implementada no nó.

Tipos de parâmetro: `int`, `float` (sliders), `choice` (select, com `choices=(...)`),
`bool`, `text`, `dir` (texto), `file_open` (envio de PNG), `file_save`,
`kernel` (matriz de pesos quadrada e ímpar, até 9×9, editada numa grade) e
`action` (botão: ao clicar, `execute` roda uma vez com `params[nome] = True`).
`execute` pode devolver `"_status": "mensagem"` para mostrar um aviso verde no nó.
`show_if=("operacao", "Mediana")` faz o widget aparecer só quando o `choice`
`operacao` vale `"Mediana"` (o valor continua chegando em `execute`).
Para algo especial, crie um tipo novo:
veja [Estendendo os cards](DEVELOPMENT.md#estendendo-os-cards).

## Comportamento

- O fluxo só executa por clique: **▶ Executar** (botão flutuante) roda tudo; o **▶** no canto
  do bloco roda só aquele bloco (se o fluxo nunca rodou, roda antes o que ele precisa).
  Mudar parâmetro, ligação ou arquivo não executa: os blocos afetados ficam laranja
  (desatualizados), mantendo o resultado antigo. Borda vermelha = erro, verde = sucesso,
  sem cor = ainda não executou. Ao executar, um bloco só roda de novo se suas entradas
  ou parâmetros mudaram (o ▶ força).
- Uma entrada aceita uma única ligação (a nova substitui a antiga); uma saída
  pode alimentar vários blocos.
- Ligações que formariam ciclo são bloqueadas no canvas e recusadas pelo backend.
- `Exibir` e `Salvar PNG` repassam a imagem, então podem ficar no meio do fluxo.
- `Salvar PNG` grava ao clicar em **Salvar**: `<Caminho>/<Nome>.png`. Caminho vazio =
  `./img` na raiz do projeto (no Docker, a pasta é montada no container); caminho
  relativo também parte da raiz. Arquivo existente é sobrescrito.

## Requisitos do TP

- [x] Leitura PNG, conversão para cinza (nós separados), Exibição, Gravação
- [x] Processamento pontual (brilho/contraste)
- [x] Convolução com máscara parametrizável + máscaras conhecidas (média, mediana, Laplaciano)
- [x] Segmentação (Limiarização)
- [x] Diferença entre imagens
- [x] Operação morfológica (Erosão; elementos Cruz e Quadrado 15×15)
- [x] Complemento
- [x] Base de imagens (`samples/`)
- [x] Executável (`docker compose up --build`)
- [x] Manual de utilização (`MANUAL.md`)
- [ ] Vídeo de demonstração (4–5 min)
