


# AGENTE TUTOR DE IDIOMAS

# 1. Descrição do Projeto

- Este projeto consiste no desenvolvimento de um agente tutor de idiomas em Python, com interface gráfica usando a biblioteca Tkinter, utilizando um modelo de linguagem (LLM) Usando API do Gemini.

- O sistema foi criado com foco educacional e permite que diferentes usuários sejam cadastrados, cada um com seu idioma de estudo, idioma preferido de resposta e nível de dificuldade. 
  O agente é capaz de responder dúvidas, traduzir frases, corrigir sentenças, explicar vocabulário e gramática, além de gerar exercícios e corrigir respostas.


# 2. Objetivo do projeto

- Desenvolver, um agente conversacional em Python, capaz de atuar como tutor de idiomas, auxiliando usuários em tarefas de aprendizagem, por meio de interação em linguagem natural.



# 3. Funcionalidade Implementadas

# 3.1 Funcionalidade Principais

                a) Entrada de texto do usuário
                b) Respostas geradas por modelo LLM
                c) Manutenção de contexto básico da conversa
                d) Tratamento de entrada vazia
                e) Tratamento simples de erros
                f) Interface gráfica com Tkinter

# 3.2 Funcionalidades Adicionais

                a) Cadastro de múltiplos usuários
                b) Seleção de usuário ativo
                c) Aba exclusiva para gerenciamento de cadastros
                d) Escolha de idioma de estudo
                e) Escolha do idioma preferido de resposta
                f) Seleção de nível de dificuldade:
                    Iniciante
                    Intermediário
                    Avançado
                g) Geração de exercícios
                h) Correção automática de respostas
                i) Histórico salvo em arquivo JSON
                j) Histórico separado por usuário
                k) Exportação do histórico do usuário ativo em PDF



# 4. Tecnologias Utilizadas

                a) Python 3
                b) Tkinter
                c) Gemini API
                d) SDK `google-genai`
                e) Biblioteca `python-dotenv`
                f) Biblioteca `reportlab`
                g) JSON para armazenamento local



# 5. Estrutura do Projeto

agente_tutor_idiomas/

├── app.py
├── README.md
├── requirements.txt
├── .env
├── cadastros_usuarios.json
├── historico_conversa.json


# 6. Instruções de Execução

Para executar o projeto, siga os passos abaixo.

---

# 6.1 Baixar ou clonar o projeto

Caso o projeto esteja em uma pasta `.zip`, extraia o arquivo para uma pasta de sua preferência.


# 6.2 Caso deseja abrir o projeto no terminal  basta acessar a pasta do projeto 

Exemplo no meu caso o projeto esta na pasta:

# cd C:\Users\baldu\OneDrive\Documentos\UFSC\IA_BD\Agente_LLM_Balduino

#  6.3 Dentro da pasta do projeto deve-se criar o ambiente virtual, para isso digite o comando abaixo
   
    py -m venv .venv

    OBS: Esse comando cria uma pasta chamada .venv, onde serão instaladas as bibliotecas do projeto.

# 6.4 Ativar o ambiente virtual, digitando o comando abaixo no terminal

    .\.venv\Scripts\Activate.ps1

--  Após ativar, o terminal deve mostrar algo parecido com:

    (.venv) PS C:\Users\baldu\OneDrive\Documentos\UFSC\IA_BD\Agente_LLM_Balduino

# 6.5 Instalar as dependências

    Com o ambiente virtual ativado, execute:

    python -m pip install --upgrade pip
    python -m pip install -r requirements.txt

    Nota:  que o arquivo requirements.txt deve conter:

            google-genai
            python-dotenv
            reportlab

# Dentro da pasta .env, você encontra o seguinte informação:
        GEMINI_API_KEY= sua_chave_aqui
        GEMINI_MODEL=gemini-2.5-flash

É nesta pasta, onde vai ser colocada a chave de API, só para ressaltar no meu caso usei a API KEY, do GEMINI.