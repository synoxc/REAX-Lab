# Usar o REAX Lab com o Codex

O REAX Lab lê ficheiros que escolhes e diz ao Codex o que encontrou. O Codex pode explicar o funcionamento com base no código disponível e usar essa informação para criar uma aplicação num projeto separado.

## Experimentar

No terminal, abre a pasta do REAX Lab. Precisas de Linux, Python 3.11 ou superior, libseccomp e Codex CLI. No Windows, podes correr esta versão dentro do WSL, com o Codex e o REAX no mesmo ambiente Linux.

```sh
python -m reax connect-codex
python -m reax authorize reax/reference/meter/1.1.py --authorized --share-source
```

Abre uma **nova sessão do Codex** e escreve:

> Usa o REAX Lab para analisar o exemplo Pulse Meter (1.1.py). Explica o que faz e mostra as linhas que sustentam a explicação. Depois cria, numa pasta nova, uma app original com as mesmas funções de medição e testes para verificar o comportamento.

## Analisar um ficheiro teu

Troca o exemplo pelo caminho para um ficheiro teu ou que tens permissão para analisar:

```sh
python -m reax authorize /caminho/para/programa.py --authorized --share-source
```

Usa `--share-source` quando queres que o Codex possa ler excertos desse código. Confirma primeiro que o ficheiro não contém palavras-passe, chaves ou outros dados privados. Sem essa opção, o REAX fornece o inventário e a estrutura que conseguiu extrair. A cópia opcional do código e o inventário ficam na base local. O Codex pode enviar as informações devolvidas pelo REAX ao modelo que estiver a usar.

Podes autorizar ficheiros de uma mesma app um a um e pedir ao Codex para os analisar em conjunto. O limite é 8 MiB por ficheiro e 128 KiB para ficheiros cujo código queiras disponibilizar. Consulta os formatos suportados e a profundidade de análise de cada um. [Cobertura por formato](architecture.md#format-coverage)

## Recuperar código a partir de um binário

Os três exemplos incluídos cobrem Linux, Windows e WebAssembly. Para disponibilizar um deles ao Codex:

```sh
python -m reax authorize reax/reference/portable/calculator.dll --authorized --decompile
```

Numa nova sessão, escreve: «Usa o REAX Lab para descompilar o `calculator.dll`. Mostra-me o C recuperado e diz que funções não conseguiste recuperar.»

No painel, podes usar **Analyze artifact**, marcar **Also recover C from supported binary functions** e descarregar o ficheiro C. Também podes exportar diretamente pelo terminal:

```sh
python -m reax decompile reax/reference/portable/calculator.dll --authorized --c > recuperado.c
```

O REAX recupera funções simples em ELF x86-64, funções exportadas em PE x86-64 e funções inteiras exportadas de WebAssembly. A recuperação pode devolver zero funções quando o binário usa instruções fora da cobertura. O compilador pode descartar informação como comentários e nomes de variáveis, pelo que o C gerado descreve a lógica reconstruída. [Detalhes e validação](recovery.md)

## Passar da análise à implementação

Pede ao Codex para separar o que conseguiu confirmar do que ainda precisa de descobrir. Em seguida, pede um plano e testes para os comportamentos importantes, e indica a pasta onde queres que crie a nova app. Podes usar uma interface e recursos teus ou que tens permissão para reproduzir. Para funções semelhantes às de uma app comercial, pede uma interface e recursos originais.

O Codex pode citar linhas do código original quando partilhas o ficheiro-fonte. Para código reconstruído, pode citar a posição das instruções no binário. O REAX Lab analisa os bytes do ficheiro sem o executar.

## Ver ou retirar o acesso

```sh
python -m reax authorized
python -m reax revoke IDENTIFICADOR
```

Isto retira o acesso da ferramenta para pedidos futuros. Mensagens e cópias anteriores continuam na sessão ou cópia de segurança onde foram guardadas.
