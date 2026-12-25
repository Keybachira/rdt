<img src="assets/cabecalho.svg" width="100%" alt="RDT RELATÓRIO DIÁRIO">
<img src="assets/corpo.svg" width="100%" alt="O RDT procura os teus projectos, com ou sem git, e vê o que mexeste num dia. Pede um resumo ao Ollama e escreve notas Markdown ligadas entre si, prontas para o grafo do Obsidian. Se o Ollama estiver desligado, usa um resumo simples. Descoberta de projectos: Desce pela pasta de projectos até achar a raiz de cada um. Reconhece .git, package.json, pyproject.toml, requirements.txt, go.mod, Cargo.toml, pom.xml e composer.json. Ignora node_modules, .venv, dist, build e pastas de arquivo. Recolha do dia: Lê commits, ficheiros mexidos e alterações pendentes do dia pedido. Sem git, usa a data de modificação dos ficheiros. Resumo: Pede 3 linhas: Feito, A meio e Amanhã começa por. Sem Ollama, escreve a lista de commits e o total por commitar. Notas ligadas: Cria uma nota por dia e uma nota por projecto, com ligações [[ ]]. Marca como adormecido o projecto parado há 3 dias ou mais. Projectos: Encontra as raízes. Dia: Commits e ficheiros. Resumo: Ollama ou simples. Notas: Markdown no vault. LINGUAGEM: Python 3 DADOS: Git, ficheiros locais IA LOCAL: Ollama NOTAS: Obsidian, Markdown python rdt.py: Relatório de hoje python rdt.py 2026-12-07: Dia específico Sem dependências externas: usa só a biblioteca padrão do Python.">

<img src="assets/seccao0.svg" width="100%" alt="COMO USAR">

```bash
python rdt.py              # relatório de hoje
python rdt.py 2026-12-07   # relatório de um dia em específico 
```

Na primeira execução, o RDT cria o `rdt.json` ao lado do script com os valores por defeito.

<img src="assets/seccao1.svg" width="100%" alt="CONFIGURAÇÃO">

Edita o `rdt.json`:

| Chave | O que faz | Por defeito |
|---|---|---|
| `vault_dir` | Pasta do vault do Obsidian onde grava as notas | `C:/Users/<utilizador>/Documents/Obsidian/RDT` |
| `pasta_projetos` | Pasta onde procura os projectos | `D:/Projects` |
| `projetos` | Projectos extra, como `nome: caminho` | `{}` |
| `ignorar` | Pastas a saltar, por parte do nome | `arquivo`, `archive`, `backup` |
| `profundidade` | Níveis de pastas a descer | `5` |
| `ollama_url` | Endereço do Ollama | `http://localhost:11434` |
| `modelo` | Modelo usado no resumo | `llama3.2:3b` |
| `dias_adormecido` | Dias parado até marcar como adormecido | `3` |

<img src="assets/seccao2.svg" width="100%" alt="SAÍDA">

```text
vault/
  Diario/2026-12-07.md   # resumo do dia, por projecto
  Projetos/nome.md    
  
  DJ
  # histórico do projecto, tag adormecido
```
