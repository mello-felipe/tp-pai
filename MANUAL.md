# Manual do PSE-Image

O PSE-Image monta fluxos de processamento de imagens ligando **blocos** num
canvas, sem programar. Cada bloco recebe uma imagem, aplica uma operação e
entrega o resultado para o próximo bloco.

![Fluxo Ler PNG → Escala de Cinza → Convolução (Mediana) → Exibir](docs/img/fluxo-mediana.png)

## 1. Executar

Requisito: Docker com Docker Compose (no Windows e no macOS, o Docker Desktop).
O primeiro build baixa as dependências: precisa de internet e leva alguns minutos.

Na pasta do projeto:

```bash
docker compose up --build
```

Quando o terminal mostrar o endereço `http://localhost:5173/`, abra-o no
navegador. Para encerrar, tecle Ctrl+C no terminal
e rode `docker compose down`.

- As imagens de teste estão na pasta `samples/` do projeto.
- O bloco **Salvar PNG** grava na pasta `img/` do projeto.
- Sem Docker (Python 3.12 e Node.js 20+): veja [DEVELOPMENT.md](DEVELOPMENT.md#rodando).

## 2. A tela

| Área | O que faz |
|---|---|
| **Blocos** (esquerda) | Lista de blocos por categoria. Passe o mouse para ver a descrição. |
| **Canvas** (centro) | Onde o fluxo é montado. Arraste o fundo para mover; role para dar zoom. |
| Controles (canto inferior esquerdo) | Zoom, enquadrar tudo e travar o canvas. |
| Minimapa (canto inferior direito) | Visão geral do fluxo. |

Cada bloco (card) tem:

- **portas de entrada** à esquerda e **de saída** à direita (os pontos pretos);
- **parâmetros** (sliders, listas, campos);
- **miniatura** da imagem, nos blocos Exibir: clique para ver em tamanho real;
- **mensagens**: em vermelho, um erro (ex.: entrada sem imagem); em verde, uma
  informação (ex.: diferença média, arquivo salvo).

## 3. Montar um fluxo

1. **Adicionar bloco:** arraste da lista para o canvas, ou clique nele (entra no centro).
2. **Ligar blocos:** arraste de uma porta de saída até uma porta de entrada.
   Uma entrada aceita uma ligação só (a nova substitui a antiga); uma saída
   pode alimentar vários blocos. Ligações que formariam ciclo não são aceitas.
3. **Remover:** clique no bloco ou na ligação e tecle Delete (ou Backspace).
4. **Ajustar:** mude os parâmetros. Nada executa sozinho: os blocos afetados
   ficam com borda laranja (desatualizados), com o resultado antigo ainda visível.
5. **Executar:** clique em **▶ Executar** (embaixo, no centro do canvas) para rodar o
   fluxo inteiro, ou no **▶** no canto superior esquerdo de um bloco para rodar só ele
   (se preciso, roda antes os blocos de que ele depende). Borda verde =
   sucesso, vermelha = erro, laranja = desatualizado.

Fluxo mínimo: **Ler PNG → Escala de Cinza → Exibir**. Os blocos de
processamento trabalham em tons de cinza, então use a Escala de Cinza logo
depois de ler a imagem. Podem existir várias imagens e vários fluxos no mesmo
canvas.

## 4. Blocos

| Bloco | Categoria | O que faz e parâmetros |
|---|---|---|
| **Ler PNG** | Interface | **Escolher PNG…** abre um PNG do computador (colorido ou cinza). |
| **Escala de Cinza** | Interface | Converte para tons de cinza: Y = 0,299 R + 0,587 G + 0,114 B. |
| **Exibir** | Interface | Mostra a imagem no card e a repassa: pode ficar no meio do fluxo. |
| **Salvar PNG** | Interface | **Salvar** grava `<Caminho>/<Nome>.png` e repassa a imagem. Caminho vazio = pasta `img/` do projeto. Arquivo com o mesmo nome é sobrescrito. No Docker, deixe o Caminho vazio: outras pastas ficam só dentro do container. |
| **Brilho e Contraste** | Processamento pontual | g = c·(f − 128) + 128 + b. **Brilho** b (−255 a 255) e **Contraste** c (0 a 3). |
| **Complemento** | Processamento pontual | Negativo: g = 255 − f. |
| **Convolução** | Filtros | **Operação:** Convolução ou Mediana. **Convolução:** **Máscara** de 3×3 a 9×9 com pesos editáveis um a um; **Preencher com…** traz Média, Gaussiana, Laplaciano, Sobel, Nitidez ou Identidade. A máscara é girada 180° e dividida pela soma dos pesos quando a soma não é 0. **Borda:** Zero (escurece a beirada) ou Replicar. **Saída:** Limitar 0–255, Valor absoluto (bordas) ou Normalizar mín–máx. **Mediana:** **Tamanho** de 3×3 a 9×9 e **Borda** (padrão Replicar). |
| **Limiarização** | Segmentação | Pixel maior que o **Limiar (T)** (0 a 255, padrão 128) vira branco; o resto vira preto. |
| **Erosão** | Morfologia | Binariza a entrada (limiar automático de Otsu) e mantém branco só o pixel em que o **Elemento estruturante** cabe inteiro no objeto. **Elemento:** Cruz (3×3) ou Quadrado 15×15. Encolhe objetos e remove pontos soltos. A faixa da borda da imagem (metade do elemento) fica preta. Com o Quadrado 15×15, leva alguns segundos. |
| **Diferença** | Comparação | Entradas A e B, do mesmo tamanho. Calcula \|A − B\| pixel a pixel: preto = iguais, mais claro = mais diferentes. Mostra a **diferença média**. |

## 5. Avaliar os resultados

- Coloque blocos **Exibir** em qualquer ponto do fluxo para comparar etapas lado a lado.
- Clique na miniatura para ver a imagem em tamanho real.
- Use **Diferença** entre a imagem original (ou de referência) e o resultado:
  quanto mais escura a imagem e menor a **diferença média**, mais parecidas as imagens.

## 6. Exemplos com a base de imagens (`samples/`)

| Objetivo | Fluxo |
|---|---|
| Remover ruído sal e pimenta | `ruido_sal_pimenta.png` → Escala de Cinza → Convolução (Mediana, 3×3) → Exibir |
| Suavizar ruído gaussiano | `ruido_gaussiano.png` → Escala de Cinza → Convolução (Gaussiana 5×5) → Exibir |
| Realçar bordas | `xadrez.png` → Escala de Cinza → Convolução (Laplaciano, saída Valor absoluto) → Exibir |
| Aumentar contraste | `baixo_contraste.png` → Escala de Cinza → Brilho e Contraste (contraste 3) → Exibir |
| Segmentar objetos | `cena_a.png` → Escala de Cinza → Limiarização (T = 128) → Exibir |
| Remover pontos soltos | `formas_binarias.png` → Escala de Cinza → Erosão (Cruz) → Exibir |
| Comparar imagens | `cena_a.png` e `cena_b.png` → Escala de Cinza (cada uma) → Diferença (A, B) → Exibir |

## 7. Problemas comuns

| Mensagem ou sintoma | O que fazer |
|---|---|
| `docker compose up` falha ao baixar pacotes | Verifique a conexão com a internet e rode de novo. |
| `port is already allocated` | Outro programa usa a porta 5173 ou 8000: feche-o (ou rode `docker compose down`) e tente de novo. |
| A página não abre | Espere o build terminar: o frontend só sobe depois do backend. `docker compose ps` mostra o estado. |
| "Backend indisponível" | O backend parou: veja o terminal, rode `docker compose up` de novo e recarregue a página. |
| "entrada 'imagem' sem imagem" | Ligue a entrada do bloco (ou escolha um arquivo no Ler PNG). |
| "entrada ... é colorida" | Coloque um bloco Escala de Cinza antes. |
| "tamanhos diferentes" (Diferença) | Use imagens com as mesmas dimensões. |
| "pasta não existe" (Salvar PNG) | Deixe o Caminho vazio para salvar em `img/`. |
| Ligação vermelha tracejada | A ligação foi recusada; o motivo aparece nela. |
