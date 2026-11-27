"""
Projeto: Agente Tutor de Idiomas

Alunos: Balduino Da Silva, Loide Padre e Manuel Etiene

Disciplina: Planejamento e Gestão de Projetos

Descrição:
Aplicação em Python com interface Tkinter para atuar como um agente tutor
de idiomas. O sistema permite:
- múltiplos cadastros de usuários;
- seleção de usuário ativo;
- conversa com o tutor;
- geração e correção de exercícios;
- escolha de idioma de estudo;
- seleção de nível de dificuldade;
- histórico salvo em JSON por usuário;
- exportação do histórico em PDF.

"""

import json
import os
import threading
from datetime import datetime
import tkinter as tk
from tkinter import ttk, messagebox
from tkinter.scrolledtext import ScrolledText

from dotenv import load_dotenv

try:
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    REPORTLAB_OK = True
except Exception:
    REPORTLAB_OK = False

try:
    from google import genai
    from google.genai import types
except Exception as e:
    raise ImportError(
        "Não foi possível importar 'google.genai'. "
        "Instale as dependências com: pip install -r requirements.txt"
    ) from e


# ============================================================
# CONFIGURAÇÕES GERAIS
# ============================================================

# Pasta onde está este main.py (o .env e os JSON ficam sempre aqui,
# independentemente da pasta de onde o programa é executado)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# override=True: o valor do .env tem prioridade sobre variáveis do Windows
load_dotenv(os.path.join(BASE_DIR, ".env"), override=True)

API_KEY = os.getenv("GEMINI_API_KEY")
MODEL_NAME = os.getenv("GEMINI_MODEL", "gemini-3.5-flash")

# Tempo máximo de espera por uma resposta do Gemini (milissegundos)
TIMEOUT_MS = 120_000

# Nível de "raciocínio" do modelo: minimal, low, medium ou high.
# "low" responde mais depressa e chega para um tutor de idiomas.
THINKING_LEVEL = os.getenv("GEMINI_THINKING_LEVEL", "low")

ARQUIVO_HISTORICO = os.path.join(BASE_DIR, "historico_conversa.json")
ARQUIVO_CADASTROS = os.path.join(BASE_DIR, "cadastros_usuarios.json")

IDIOMAS_ESTUDO = [
    "Inglês",
    "Espanhol",
    "Português",
    "Francês",
    "Italiano",
    "Alemão",
]

IDIOMAS_RESPOSTA = [
    "automático",
    "português",
    "inglês",
    "espanhol",
    "francês",
    "italiano",
    "alemão",
]

NIVEIS = [
    "Iniciante",
    "Intermediário",
    "Avançado",
]


# ============================================================
# FUNÇÕES AUXILIARES
# ============================================================

def timestamp():
    return datetime.now().strftime("%H:%M")


def timestamp_completo():
    return datetime.now().strftime("%d/%m/%Y %H:%M:%S")


def detectar_idioma_simples(texto: str) -> str:
    """
    Detecção simples baseada em palavras frequentes.
    Serve apenas como apoio quando a opção estiver em 'automático'.
    """
    t = texto.lower().strip()

    if not t:
        return "português"

    marcadores_en = ["the", "is", "are", "what", "how", "translate", "correct", "hello", "why"]
    marcadores_es = ["hola", "cómo", "qué", "traduce", "corrige", "gracias", "buenos"]
    marcadores_fr = ["bonjour", "comment", "quoi", "merci", "corrige", "traduis"]
    marcadores_it = ["ciao", "come", "grazie", "traduci", "correggi"]
    marcadores_de = ["hallo", "wie", "danke", "übersetze", "korrigiere"]

    for m in marcadores_en:
        if m in t:
            return "inglês"
    for m in marcadores_es:
        if m in t:
            return "espanhol"
    for m in marcadores_fr:
        if m in t:
            return "francês"
    for m in marcadores_it:
        if m in t:
            return "italiano"
    for m in marcadores_de:
        if m in t:
            return "alemão"

    return "português"


def quebrar_linhas_pdf(texto, limite=95):
    palavras = texto.split()
    linhas = []
    atual = ""

    for palavra in palavras:
        candidato = palavra if not atual else atual + " " + palavra
        if len(candidato) <= limite:
            atual = candidato
        else:
            linhas.append(atual)
            atual = palavra

    if atual:
        linhas.append(atual)

    return linhas


# ============================================================
# CLASSE PRINCIPAL
# ============================================================

class AgenteTutorIdiomasApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Agente Tutor de Idiomas")
        self.root.geometry("1280x840")
        self.root.minsize(1080, 740)

        if not API_KEY:
            messagebox.showerror(
                "Erro de configuração",
                "A variável GEMINI_API_KEY não foi encontrada.\n"
                "Crie um arquivo .env com sua chave."
            )
            self.root.destroy()
            return

        self.client = genai.Client(
            api_key=API_KEY,
            http_options=types.HttpOptions(timeout=TIMEOUT_MS)
        )
        self.config_geracao = types.GenerateContentConfig(
            thinking_config=types.ThinkingConfig(thinking_level=THINKING_LEVEL)
        )
        print(
            f"[LLM] modelo: {MODEL_NAME} | thinking: {THINKING_LEVEL} | "
            f"chave: {API_KEY[:6]}...{API_KEY[-4:]}",
            flush=True
        )

        self.historico = self.carregar_historico()
        self.cadastros = self.carregar_cadastros()
        self.perfil = self.cadastros[0] if self.cadastros else None
        self.exercicio_atual = None

        self.criar_variaveis()
        self.criar_interface()

        if self.perfil:
            self.preencher_variaveis_do_perfil()
            self.atualizar_lista_cadastros()
        else:
            self.adicionar_sistema_global(
                "Nenhum usuário cadastrado. Vá até a aba 'Cadastros' para adicionar um novo usuário."
            )

        self.atualizar_cabecalho()
        self.recarregar_chat()
        self.recarregar_exercicio()
        self.entrada_mensagem.focus_set()

    # --------------------------------------------------------
    # DADOS
    # --------------------------------------------------------

    def carregar_historico(self):
        if os.path.exists(ARQUIVO_HISTORICO):
            try:
                with open(ARQUIVO_HISTORICO, "r", encoding="utf-8") as f:
                    dados = json.load(f)
                    if isinstance(dados, list):
                        return dados
            except Exception:
                return []
        return []

    def salvar_historico(self):
        with open(ARQUIVO_HISTORICO, "w", encoding="utf-8") as f:
            json.dump(self.historico, f, ensure_ascii=False, indent=4)

    def carregar_cadastros(self):
        if os.path.exists(ARQUIVO_CADASTROS):
            try:
                with open(ARQUIVO_CADASTROS, "r", encoding="utf-8") as f:
                    dados = json.load(f)
                    if isinstance(dados, list):
                        return dados
            except Exception:
                return []
        return []

    def salvar_cadastros(self):
        with open(ARQUIVO_CADASTROS, "w", encoding="utf-8") as f:
            json.dump(self.cadastros, f, ensure_ascii=False, indent=4)

    def criar_variaveis(self):
        self.var_idioma_estudo = tk.StringVar(value="Inglês")
        self.var_idioma_resposta = tk.StringVar(value="automático")
        self.var_nivel = tk.StringVar(value="Iniciante")

    def obter_email_ativo(self):
        return self.perfil.get("email") if self.perfil else None

    def obter_nome_ativo(self):
        return self.perfil.get("nome") if self.perfil else "Sem usuário"

    def obter_indice_perfil_ativo(self):
        if not self.perfil:
            return None

        email = self.perfil.get("email")
        for i, cadastro in enumerate(self.cadastros):
            if cadastro.get("email") == email:
                return i
        return None

    def preencher_variaveis_do_perfil(self):
        if not self.perfil:
            return

        self.var_idioma_estudo.set(self.perfil.get("idioma_estudo", "Inglês"))
        self.var_idioma_resposta.set(self.perfil.get("idioma_resposta", "automático"))
        self.var_nivel.set(self.perfil.get("nivel", "Iniciante"))

    def atualizar_configuracoes(self):
        if not self.perfil:
            return

        self.perfil["idioma_estudo"] = self.var_idioma_estudo.get()
        self.perfil["idioma_resposta"] = self.var_idioma_resposta.get()
        self.perfil["nivel"] = self.var_nivel.get()
        self.perfil["data_atualizacao"] = timestamp_completo()

        indice = self.obter_indice_perfil_ativo()
        if indice is not None:
            self.cadastros[indice] = self.perfil
            self.salvar_cadastros()

        self.atualizar_cabecalho()
        self.atualizar_lista_cadastros()

    # --------------------------------------------------------
    # INTERFACE
    # --------------------------------------------------------

    def criar_interface(self):
        self.frame_principal = ttk.Frame(self.root, padding=10)
        self.frame_principal.pack(fill="both", expand=True)

        # Cabeçalho

        self.frame_topo = ttk.Frame(self.frame_principal)
        self.frame_topo.pack(fill="x", pady=(0, 10))

        self.label_titulo = ttk.Label(
            self.frame_topo,
            text="Agente Tutor de Idiomas",
            font=("Arial", 18, "bold")
        )
        self.label_titulo.pack(side="left")

        self.label_usuario = ttk.Label(
            self.frame_topo,
            text="Usuário: - | Idioma: - | Nível: -",
            font=("Arial", 11)
        )
        self.label_usuario.pack(side="right")

        # Configurações

        self.frame_config = ttk.LabelFrame(
            self.frame_principal,
            text="Configurações do usuário ativo",
            padding=12
        )
        self.frame_config.pack(fill="x", pady=(0, 10))

        ttk.Label(self.frame_config, text="Idioma de estudo:").grid(row=0, column=0, padx=6, pady=6, sticky="w")
        self.combo_idioma_estudo = ttk.Combobox(
            self.frame_config,
            values=IDIOMAS_ESTUDO,
            textvariable=self.var_idioma_estudo,
            state="readonly",
            width=16
        )
        self.combo_idioma_estudo.grid(row=0, column=1, padx=6, pady=6, sticky="w")

        ttk.Label(self.frame_config, text="Idioma preferido:").grid(row=0, column=2, padx=6, pady=6, sticky="w")
        self.combo_idioma_resposta = ttk.Combobox(
            self.frame_config,
            values=IDIOMAS_RESPOSTA,
            textvariable=self.var_idioma_resposta,
            state="readonly",
            width=16
        )
        self.combo_idioma_resposta.grid(row=0, column=3, padx=6, pady=6, sticky="w")

        ttk.Label(self.frame_config, text="Nível:").grid(row=0, column=4, padx=6, pady=6, sticky="w")
        self.combo_nivel = ttk.Combobox(
            self.frame_config,
            values=NIVEIS,
            textvariable=self.var_nivel,
            state="readonly",
            width=16
        )
        self.combo_nivel.grid(row=0, column=5, padx=6, pady=6, sticky="w")

        self.combo_idioma_estudo.bind("<<ComboboxSelected>>", lambda e: self.atualizar_configuracoes())
        self.combo_idioma_resposta.bind("<<ComboboxSelected>>", lambda e: self.atualizar_configuracoes())
        self.combo_nivel.bind("<<ComboboxSelected>>", lambda e: self.atualizar_configuracoes())

        self.frame_botoes_topo = ttk.Frame(self.frame_config)
        self.frame_botoes_topo.grid(row=1, column=0, columnspan=6, sticky="w", pady=(8, 0))

        ttk.Button(
            self.frame_botoes_topo,
            text="Ir para cadastros",
            command=lambda: self.notebook.select(self.aba_cadastros)
        ).pack(side="left", padx=(0, 8))

        ttk.Button(
            self.frame_botoes_topo,
            text="Exportar PDF",
            command=self.exportar_pdf
        ).pack(side="left", padx=(0, 8))

        ttk.Button(
            self.frame_botoes_topo,
            text="Salvar JSON",
            command=self.salvar_historico_manual
        ).pack(side="left", padx=(0, 8))

        ttk.Button(
            self.frame_botoes_topo,
            text="Limpar histórico do usuário",
            command=self.limpar_tudo
        ).pack(side="left")

        # Notebook
        self.notebook = ttk.Notebook(self.frame_principal)
        self.notebook.pack(fill="both", expand=True)

        self.criar_aba_cadastros()
        self.criar_aba_conversa()
        self.criar_aba_exercicios()

    def criar_aba_cadastros(self):
        self.aba_cadastros = ttk.Frame(self.notebook)
        self.notebook.add(self.aba_cadastros, text="Cadastros")

        self.aba_cadastros.grid_columnconfigure(0, weight=1)
        self.aba_cadastros.grid_columnconfigure(1, weight=1)
        self.aba_cadastros.grid_rowconfigure(1, weight=1)

        ttk.Label(
            self.aba_cadastros,
            text="Adição e gerenciamento de cadastros de usuários",
            font=("Arial", 11, "bold")
        ).grid(row=0, column=0, columnspan=2, sticky="w", padx=10, pady=(10, 8))

        # Formulário
        frame_form = ttk.LabelFrame(self.aba_cadastros, text="Novo cadastro / edição", padding=10)
        frame_form.grid(row=1, column=0, sticky="nsew", padx=(10, 5), pady=5)

        ttk.Label(frame_form, text="Nome:").grid(row=0, column=0, sticky="w", pady=6)
        self.entry_cadastro_nome = ttk.Entry(frame_form, width=32)
        self.entry_cadastro_nome.grid(row=0, column=1, sticky="ew", pady=6)

        ttk.Label(frame_form, text="E-mail:").grid(row=1, column=0, sticky="w", pady=6)
        self.entry_cadastro_email = ttk.Entry(frame_form, width=32)
        self.entry_cadastro_email.grid(row=1, column=1, sticky="ew", pady=6)

        ttk.Label(frame_form, text="Idioma de estudo:").grid(row=2, column=0, sticky="w", pady=6)
        self.combo_cadastro_idioma_tab = ttk.Combobox(
            frame_form,
            values=IDIOMAS_ESTUDO,
            state="readonly",
            width=29
        )
        self.combo_cadastro_idioma_tab.grid(row=2, column=1, sticky="ew", pady=6)
        self.combo_cadastro_idioma_tab.set("Inglês")

        ttk.Label(frame_form, text="Idioma preferido:").grid(row=3, column=0, sticky="w", pady=6)
        self.combo_cadastro_resp_tab = ttk.Combobox(
            frame_form,
            values=IDIOMAS_RESPOSTA,
            state="readonly",
            width=29
        )
        self.combo_cadastro_resp_tab.grid(row=3, column=1, sticky="ew", pady=6)
        self.combo_cadastro_resp_tab.set("automático")

        ttk.Label(frame_form, text="Nível:").grid(row=4, column=0, sticky="w", pady=6)
        self.combo_cadastro_nivel_tab = ttk.Combobox(
            frame_form,
            values=NIVEIS,
            state="readonly",
            width=29
        )
        self.combo_cadastro_nivel_tab.grid(row=4, column=1, sticky="ew", pady=6)
        self.combo_cadastro_nivel_tab.set("Iniciante")

        frame_btn_form = ttk.Frame(frame_form)
        frame_btn_form.grid(row=5, column=0, columnspan=2, sticky="w", pady=(10, 0))

        ttk.Button(
            frame_btn_form,
            text="Adicionar cadastro",
            command=self.adicionar_novo_cadastro
        ).pack(side="left", padx=(0, 8))

        ttk.Button(
            frame_btn_form,
            text="Atualizar selecionado",
            command=self.atualizar_cadastro_selecionado
        ).pack(side="left", padx=(0, 8))

        ttk.Button(
            frame_btn_form,
            text="Limpar formulário",
            command=self.limpar_formulario_cadastro_tab
        ).pack(side="left")

        # Lista
        frame_lista = ttk.LabelFrame(self.aba_cadastros, text="Usuários cadastrados", padding=10)
        frame_lista.grid(row=1, column=1, sticky="nsew", padx=(5, 10), pady=5)

        self.lista_cadastros = tk.Listbox(frame_lista, height=16, font=("Arial", 10))
        self.lista_cadastros.pack(fill="both", expand=True)
        self.lista_cadastros.bind("<<ListboxSelect>>", self.selecionar_cadastro_por_indice)

        frame_btn_lista = ttk.Frame(frame_lista)
        frame_btn_lista.pack(fill="x", pady=(10, 0))

        ttk.Button(
            frame_btn_lista,
            text="Usar cadastro selecionado",
            command=self.selecionar_cadastro_por_indice
        ).pack(side="left", padx=(0, 8))

        ttk.Button(
            frame_btn_lista,
            text="Remover cadastro",
            command=self.remover_cadastro_selecionado
        ).pack(side="left")

    def criar_aba_conversa(self):
        self.aba_conversa = ttk.Frame(self.notebook)
        self.notebook.add(self.aba_conversa, text="Conversa")

        self.aba_conversa.grid_rowconfigure(1, weight=1)
        self.aba_conversa.grid_columnconfigure(0, weight=1)

        self.label_info_conversa = ttk.Label(
            self.aba_conversa,
            text="Tire dúvidas, peça traduções, correções e explicações."
        )
        self.label_info_conversa.grid(row=0, column=0, sticky="w", padx=10, pady=(10, 5))

        self.area_chat = ScrolledText(
            self.aba_conversa,
            wrap=tk.WORD,
            height=22,
            font=("Arial", 11),
            state="disabled"
        )
        self.area_chat.grid(row=1, column=0, sticky="nsew", padx=10, pady=5)

        self.label_mensagem = ttk.Label(self.aba_conversa, text="Sua mensagem")
        self.label_mensagem.grid(row=2, column=0, sticky="w", padx=10, pady=(8, 2))

        self.entrada_mensagem = tk.Text(
            self.aba_conversa,
            height=6,
            wrap=tk.WORD,
            font=("Arial", 11)
        )
        self.entrada_mensagem.grid(row=3, column=0, sticky="ew", padx=10, pady=(0, 5))

        self.frame_botoes_conversa = ttk.Frame(self.aba_conversa)
        self.frame_botoes_conversa.grid(row=4, column=0, sticky="ew", padx=10, pady=(0, 10))

        self.btn_enviar = ttk.Button(
            self.frame_botoes_conversa,
            text="Enviar mensagem",
            command=self.enviar_mensagem
        )
        self.btn_enviar.pack(side="left", padx=(0, 8))

        self.btn_limpar_msg = ttk.Button(
            self.frame_botoes_conversa,
            text="Limpar campo",
            command=self.limpar_campo_mensagem
        )
        self.btn_limpar_msg.pack(side="left")

        self.label_atalho_conversa = ttk.Label(
            self.frame_botoes_conversa,
            text="Ctrl+Enter: enviar | Enter: nova linha"
        )
        self.label_atalho_conversa.pack(side="right")

        self.entrada_mensagem.bind("<Control-Return>", self.enviar_mensagem_evento)

    def criar_aba_exercicios(self):
        self.aba_exercicios = ttk.Frame(self.notebook)
        self.notebook.add(self.aba_exercicios, text="Exercícios")

        self.aba_exercicios.grid_rowconfigure(1, weight=1)
        self.aba_exercicios.grid_rowconfigure(4, weight=1)
        self.aba_exercicios.grid_rowconfigure(7, weight=1)
        self.aba_exercicios.grid_columnconfigure(0, weight=1)

        self.label_info_exercicio = ttk.Label(
            self.aba_exercicios,
            text="Gere exercícios, responda e receba correção."
        )
        self.label_info_exercicio.grid(row=0, column=0, sticky="w", padx=10, pady=(10, 5))

        self.area_exercicio = ScrolledText(
            self.aba_exercicios,
            wrap=tk.WORD,
            height=10,
            font=("Arial", 11),
            state="disabled"
        )
        self.area_exercicio.grid(row=1, column=0, sticky="nsew", padx=10, pady=5)

        self.frame_botoes_exercicio = ttk.Frame(self.aba_exercicios)
        self.frame_botoes_exercicio.grid(row=2, column=0, sticky="ew", padx=10, pady=(4, 6))

        self.btn_gerar_exercicio = ttk.Button(
            self.frame_botoes_exercicio,
            text="Gerar exercício",
            command=self.gerar_exercicio
        )
        self.btn_gerar_exercicio.pack(side="left", padx=(0, 8))

        self.btn_limpar_exercicio = ttk.Button(
            self.frame_botoes_exercicio,
            text="Limpar resposta",
            command=self.limpar_resposta_exercicio
        )
        self.btn_limpar_exercicio.pack(side="left")

        self.label_resposta_exercicio = ttk.Label(
            self.aba_exercicios,
            text="Sua resposta ao exercício"
        )
        self.label_resposta_exercicio.grid(row=3, column=0, sticky="w", padx=10, pady=(6, 2))

        self.entrada_resposta_exercicio = tk.Text(
            self.aba_exercicios,
            height=6,
            wrap=tk.WORD,
            font=("Arial", 11)
        )
        self.entrada_resposta_exercicio.grid(row=4, column=0, sticky="nsew", padx=10, pady=(0, 5))

        self.frame_botoes_resposta = ttk.Frame(self.aba_exercicios)
        self.frame_botoes_resposta.grid(row=5, column=0, sticky="ew", padx=10, pady=(0, 6))

        self.btn_corrigir = ttk.Button(
            self.frame_botoes_resposta,
            text="Enviar resposta",
            command=self.corrigir_exercicio
        )
        self.btn_corrigir.pack(side="left", padx=(0, 8))

        self.btn_limpar_feedback = ttk.Button(
            self.frame_botoes_resposta,
            text="Limpar feedback",
            command=self.limpar_feedback_exercicio
        )
        self.btn_limpar_feedback.pack(side="left")

        self.label_feedback = ttk.Label(
            self.aba_exercicios,
            text="Correção e feedback"
        )
        self.label_feedback.grid(row=6, column=0, sticky="w", padx=10, pady=(6, 2))

        self.area_feedback = ScrolledText(
            self.aba_exercicios,
            wrap=tk.WORD,
            height=10,
            font=("Arial", 11),
            state="disabled"
        )
        self.area_feedback.grid(row=7, column=0, sticky="nsew", padx=10, pady=(0, 10))

        self.entrada_resposta_exercicio.bind("<Control-Return>", self.corrigir_exercicio_evento)

    # --------------------------------------------------------
    # CADASTROS
    # --------------------------------------------------------

    def atualizar_lista_cadastros(self):
        self.lista_cadastros.delete(0, tk.END)

        for i, cadastro in enumerate(self.cadastros):
            nome = cadastro.get("nome", f"Usuário {i + 1}")
            idioma = cadastro.get("idioma_estudo", "-")
            nivel = cadastro.get("nivel", "-")
            self.lista_cadastros.insert(tk.END, f"{nome} | {idioma} | {nivel}")

        indice = self.obter_indice_perfil_ativo()
        if indice is not None:
            self.lista_cadastros.selection_clear(0, tk.END)
            self.lista_cadastros.selection_set(indice)
            self.lista_cadastros.see(indice)

    def limpar_formulario_cadastro_tab(self):
        self.entry_cadastro_nome.delete(0, tk.END)
        self.entry_cadastro_email.delete(0, tk.END)
        self.combo_cadastro_idioma_tab.set("Inglês")
        self.combo_cadastro_resp_tab.set("automático")
        self.combo_cadastro_nivel_tab.set("Iniciante")
        self.entry_cadastro_nome.focus_set()

    def preencher_formulario_com_perfil(self, perfil):
        self.entry_cadastro_nome.delete(0, tk.END)
        self.entry_cadastro_nome.insert(0, perfil.get("nome", ""))

        self.entry_cadastro_email.delete(0, tk.END)
        self.entry_cadastro_email.insert(0, perfil.get("email", ""))

        self.combo_cadastro_idioma_tab.set(perfil.get("idioma_estudo", "Inglês"))
        self.combo_cadastro_resp_tab.set(perfil.get("idioma_resposta", "automático"))
        self.combo_cadastro_nivel_tab.set(perfil.get("nivel", "Iniciante"))

    def validar_dados_cadastro(self, nome, email):
        if not nome:
            messagebox.showwarning("Atenção", "Informe o nome do usuário.")
            return False

        if not email:
            messagebox.showwarning("Atenção", "Informe o e-mail do usuário.")
            return False

        if "@" not in email or "." not in email:
            messagebox.showwarning("Atenção", "Informe um e-mail válido.")
            return False

        return True

    def adicionar_novo_cadastro(self):
        nome = self.entry_cadastro_nome.get().strip()
        email = self.entry_cadastro_email.get().strip()
        idioma_estudo = self.combo_cadastro_idioma_tab.get().strip()
        idioma_resposta = self.combo_cadastro_resp_tab.get().strip()
        nivel = self.combo_cadastro_nivel_tab.get().strip()

        if not self.validar_dados_cadastro(nome, email):
            return

        for cadastro in self.cadastros:
            if cadastro.get("email", "").lower() == email.lower():
                messagebox.showwarning(
                    "Atenção",
                    "Já existe um cadastro com esse e-mail."
                )
                return

        novo = {
            "nome": nome,
            "email": email,
            "idioma_estudo": idioma_estudo or "Inglês",
            "idioma_resposta": idioma_resposta or "automático",
            "nivel": nivel or "Iniciante",
            "data_atualizacao": timestamp_completo()
        }

        self.cadastros.append(novo)
        self.perfil = novo

        self.salvar_cadastros()
        self.preencher_variaveis_do_perfil()
        self.atualizar_cabecalho()
        self.atualizar_lista_cadastros()
        self.preencher_formulario_com_perfil(novo)
        self.recarregar_chat()
        self.recarregar_exercicio()

        self.adicionar_sistema_chat(f"Novo cadastro criado: {nome}")
        messagebox.showinfo("Sucesso", "Cadastro adicionado com sucesso.")

    def selecionar_cadastro_por_indice(self, event=None):
        selecionado = self.lista_cadastros.curselection()
        if not selecionado:
            return

        indice = selecionado[0]
        self.perfil = self.cadastros[indice]

        self.preencher_variaveis_do_perfil()
        self.atualizar_cabecalho()
        self.preencher_formulario_com_perfil(self.perfil)
        self.recarregar_chat()
        self.recarregar_exercicio()

    def atualizar_cadastro_selecionado(self):
        selecionado = self.lista_cadastros.curselection()
        if not selecionado:
            messagebox.showwarning("Atenção", "Selecione um cadastro na lista para atualizar.")
            return

        indice = selecionado[0]

        nome = self.entry_cadastro_nome.get().strip()
        email = self.entry_cadastro_email.get().strip()
        idioma_estudo = self.combo_cadastro_idioma_tab.get().strip()
        idioma_resposta = self.combo_cadastro_resp_tab.get().strip()
        nivel = self.combo_cadastro_nivel_tab.get().strip()

        if not self.validar_dados_cadastro(nome, email):
            return

        for i, cadastro in enumerate(self.cadastros):
            if i != indice and cadastro.get("email", "").lower() == email.lower():
                messagebox.showwarning(
                    "Atenção",
                    "Já existe outro cadastro com esse e-mail."
                )
                return

        email_antigo = self.cadastros[indice].get("email")

        self.cadastros[indice] = {
            "nome": nome,
            "email": email,
            "idioma_estudo": idioma_estudo or "Inglês",
            "idioma_resposta": idioma_resposta or "automático",
            "nivel": nivel or "Iniciante",
            "data_atualizacao": timestamp_completo()
        }

        # Atualiza histórico caso e-mail mude
        if email_antigo != email:
            for item in self.historico:
                if item.get("usuario_email") == email_antigo:
                    item["usuario_email"] = email
            self.salvar_historico()

        self.perfil = self.cadastros[indice]

        self.salvar_cadastros()
        self.preencher_variaveis_do_perfil()
        self.atualizar_cabecalho()
        self.atualizar_lista_cadastros()
        self.recarregar_chat()
        self.recarregar_exercicio()

        messagebox.showinfo("Sucesso", "Cadastro atualizado com sucesso.")

    def remover_cadastro_selecionado(self):
        selecionado = self.lista_cadastros.curselection()
        if not selecionado:
            messagebox.showwarning("Atenção", "Selecione um cadastro para remover.")
            return

        indice = selecionado[0]
        nome = self.cadastros[indice].get("nome", "Usuário")
        email = self.cadastros[indice].get("email")

        confirmar = messagebox.askyesno(
            "Confirmar remoção",
            f"Deseja remover o cadastro de {nome}?"
        )
        if not confirmar:
            return

        del self.cadastros[indice]

        # Remove histórico do usuário removido
        
        self.historico = [
            item for item in self.historico
            if item.get("usuario_email") != email
        ]

        if self.cadastros:
            self.perfil = self.cadastros[0]
            self.preencher_variaveis_do_perfil()
        else:
            self.perfil = None
            self.var_idioma_estudo.set("Inglês")
            self.var_idioma_resposta.set("automático")
            self.var_nivel.set("Iniciante")

        self.salvar_cadastros()
        self.salvar_historico()
        self.atualizar_lista_cadastros()
        self.atualizar_cabecalho()
        self.limpar_formulario_cadastro_tab()
        self.recarregar_chat()
        self.recarregar_exercicio()

        if self.perfil:
            self.adicionar_sistema_chat(f"Cadastro removido: {nome}")
        else:
            self.adicionar_sistema_global("Todos os cadastros foram removidos.")

    def atualizar_cabecalho(self):
        nome = self.perfil.get("nome", "-") if self.perfil else "-"
        idioma = self.var_idioma_estudo.get() if self.perfil else "-"
        nivel = self.var_nivel.get() if self.perfil else "-"

        self.label_usuario.config(
            text=f"Usuário: {nome} | Idioma: {idioma} | Nível: {nivel}"
        )

    def garantir_usuario_ativo(self):
        if self.perfil:
            return True

        messagebox.showwarning(
            "Atenção",
            "Nenhum usuário está cadastrado.\n"
            "Adicione um cadastro na aba 'Cadastros' para continuar."
        )
        self.notebook.select(self.aba_cadastros)
        return False

    # --------------------------------------------------------
    # HISTÓRICO / CHAT
    # --------------------------------------------------------

    def obter_historico_do_usuario_ativo(self, tipos=None):
        email = self.obter_email_ativo()
        itens = []

        for item in self.historico:
            if tipos and item.get("tipo") not in tipos:
                continue

            if email:
                if item.get("usuario_email") == email:
                    itens.append(item)
            else:
                if item.get("usuario_email") is None:
                    itens.append(item)

        return itens

    def adicionar_ao_historico(self, role, content, tipo="chat"):
        registro = {
            "timestamp": timestamp(),
            "timestamp_completo": timestamp_completo(),
            "role": role,
            "content": content,
            "tipo": tipo,
            "usuario_email": self.obter_email_ativo()
        }
        self.historico.append(registro)
        self.salvar_historico()

    def adicionar_sistema_global(self, texto):
        registro = {
            "timestamp": timestamp(),
            "timestamp_completo": timestamp_completo(),
            "role": "Sistema",
            "content": texto,
            "tipo": "sistema",
            "usuario_email": None
        }
        self.historico.append(registro)
        self.salvar_historico()

    def adicionar_chat_visual(self, role, content):
        self.area_chat.config(state="normal")
        self.area_chat.insert(tk.END, f"[{timestamp()}] {role}: {content}\n\n")
        self.area_chat.see(tk.END)
        self.area_chat.config(state="disabled")

    def adicionar_sistema_chat(self, texto):
        if not self.garantir_usuario_ativo():
            return
        self.adicionar_ao_historico("Sistema", texto, tipo="sistema")
        self.recarregar_chat()

    def recarregar_chat(self):
        self.area_chat.config(state="normal")
        self.area_chat.delete("1.0", tk.END)

        itens = self.obter_historico_do_usuario_ativo(tipos=["chat", "sistema"])

        for item in itens:
            self.area_chat.insert(
                tk.END,
                f"[{item.get('timestamp', '--:--')}] {item.get('role', '---')}: {item.get('content', '')}\n\n"
            )

        self.area_chat.see(tk.END)
        self.area_chat.config(state="disabled")

    def limpar_campo_mensagem(self):
        self.entrada_mensagem.delete("1.0", tk.END)
        self.entrada_mensagem.focus_set()

    def enviar_mensagem_evento(self, event):
        self.enviar_mensagem()
        return "break"

    def enviar_mensagem(self):
        if not self.garantir_usuario_ativo():
            return

        mensagem = self.entrada_mensagem.get("1.0", tk.END).strip()

        if not mensagem:
            messagebox.showwarning("Atenção", "Digite uma mensagem antes de enviar.")
            return

        self.adicionar_ao_historico("Você", mensagem, tipo="chat")
        self.recarregar_chat()
        self.limpar_campo_mensagem()

        self.btn_enviar.config(state="disabled")
        self.btn_gerar_exercicio.config(state="disabled")
        self.btn_corrigir.config(state="disabled")

        threading.Thread(
            target=self.processar_mensagem_llm,
            args=(mensagem,),
            daemon=True
        ).start()

    def processar_mensagem_llm(self, mensagem_usuario):
        print(f"[LLM] chat: a enviar para {MODEL_NAME}...", flush=True)
        try:
            resposta = self.gerar_resposta_tutor(mensagem_usuario)
            print("[LLM] chat: resposta recebida", flush=True)
        except Exception as e:
            print(f"[LLM] chat: erro: {e!r}", flush=True)
            resposta = f"Ocorreu um erro ao processar sua mensagem.\nDetalhes: {e}"
        self.root.after(0, lambda: self.finalizar_resposta_chat(resposta))

    def finalizar_resposta_chat(self, resposta):
        self.adicionar_ao_historico("Agente", resposta, tipo="chat")
        self.recarregar_chat()

        self.btn_enviar.config(state="normal")
        self.btn_gerar_exercicio.config(state="normal")
        self.btn_corrigir.config(state="normal")

        self.entrada_mensagem.focus_set()

    # --------------------------------------------------------
    # LLM
    # --------------------------------------------------------

    def idioma_resposta_ativo(self, texto_usuario=""):
        pref = self.var_idioma_resposta.get().strip().lower()
        if pref == "automático":
            return detectar_idioma_simples(texto_usuario)
        return pref

    def construir_contexto_conversa(self, limite=10):
        itens_chat = self.obter_historico_do_usuario_ativo(tipos=["chat"])
        ultimos = itens_chat[-limite:]

        partes = []
        for item in ultimos:
            partes.append(f"{item['role']}: {item['content']}")
        return "\n".join(partes)

    def gerar_resposta_tutor(self, mensagem_usuario):
        idioma_estudo = self.var_idioma_estudo.get()
        nivel = self.var_nivel.get()
        idioma_resposta = self.idioma_resposta_ativo(mensagem_usuario)
        nome = self.perfil.get("nome", "Usuário") if self.perfil else "Usuário"

        contexto = self.construir_contexto_conversa()

        prompt = f"""
Você é um Agente Tutor de Idiomas educacional.

Dados do aluno:
- Nome: {nome}
- Idioma de estudo: {idioma_estudo}
- Nível: {nivel}
- Idioma preferido da resposta: {idioma_resposta}

Regras:
1. Responda de forma didática, clara e amigável.
2. Ajude com tradução, correção, vocabulário, gramática e conversação.
3. Sempre que possível:
   - dê a resposta correta;
   - explique de forma breve;
   - forneça 1 exemplo adicional.
4. Considere o nível do aluno.
5. Responda preferencialmente em {idioma_resposta}.
6. Se o usuário perguntar algo fora do tema idiomas, responda brevemente e tente redirecionar para o aprendizado.

Histórico recente:
{contexto}

Nova mensagem do aluno:
{mensagem_usuario}
"""

        resposta = self.client.models.generate_content(
            model=MODEL_NAME,
            contents=prompt,
            config=self.config_geracao
        )

        texto = getattr(resposta, "text", None)
        if not texto:
            return "Desculpe, não consegui gerar uma resposta válida no momento."

        return texto.strip()

    def gerar_texto_exercicio(self):
        idioma_estudo = self.var_idioma_estudo.get()
        nivel = self.var_nivel.get()
        idioma_resposta = self.idioma_resposta_ativo()

        prompt = f"""
Gere 1 exercício de idioma para um aluno.

Configuração:
- Idioma de estudo: {idioma_estudo}
- Nível: {nivel}
- Idioma da explicação: {idioma_resposta}

Regras:
1. Gere apenas 1 exercício.
2. O exercício deve ser adequado ao nível {nivel}.
3. Pode ser de tradução, vocabulário, gramática ou formação de frase.
4. Inclua uma dica curta.
5. Não inclua a resposta correta ainda.
6. Responda em formato simples:

Exercício:
...
Dica:
...
"""

        resposta = self.client.models.generate_content(
            model=MODEL_NAME,
            contents=prompt,
            config=self.config_geracao
        )

        texto = getattr(resposta, "text", None)
        if not texto:
            return "Não foi possível gerar um exercício agora."

        return texto.strip()

    def corrigir_resposta_exercicio_llm(self, exercicio, resposta_aluno):
        idioma_estudo = self.var_idioma_estudo.get()
        nivel = self.var_nivel.get()
        idioma_resposta = self.idioma_resposta_ativo(resposta_aluno)

        prompt = f"""
Você é um corretor educacional de exercícios de idiomas.

Configuração:
- Idioma de estudo: {idioma_estudo}
- Nível: {nivel}
- Idioma da resposta: {idioma_resposta}

Exercício:
{exercicio}

Resposta do aluno:
{resposta_aluno}

Faça a correção com este formato:

Resultado: (Correta / Parcialmente correta / Incorreta)

Correção:
...

Explicação:
...

Sugestão de melhoria:
...

Exemplo adicional:
...
"""

        resposta = self.client.models.generate_content(
            model=MODEL_NAME,
            contents=prompt,
            config=self.config_geracao
        )

        texto = getattr(resposta, "text", None)
        if not texto:
            return "Não foi possível corrigir a resposta no momento."

        return texto.strip()

    # --------------------------------------------------------
    # EXERCÍCIOS
    # --------------------------------------------------------

    def set_texto_widget(self, widget, texto):
        widget.config(state="normal")
        widget.delete("1.0", tk.END)
        widget.insert(tk.END, texto)
        widget.see(tk.END)
        widget.config(state="disabled")

    def recarregar_exercicio(self):
        self.set_texto_widget(self.area_exercicio, "")
        self.set_texto_widget(self.area_feedback, "")
        self.entrada_resposta_exercicio.delete("1.0", tk.END)
        self.exercicio_atual = None

    def limpar_resposta_exercicio(self):
        self.entrada_resposta_exercicio.delete("1.0", tk.END)
        self.entrada_resposta_exercicio.focus_set()

    def limpar_feedback_exercicio(self):
        self.set_texto_widget(self.area_feedback, "")
        self.entrada_resposta_exercicio.focus_set()

    def gerar_exercicio(self):
        if not self.garantir_usuario_ativo():
            return

        self.set_texto_widget(self.area_exercicio, "Gerando exercício, aguarde...")
        self.set_texto_widget(self.area_feedback, "")

        self.btn_gerar_exercicio.config(state="disabled")
        self.btn_enviar.config(state="disabled")
        self.btn_corrigir.config(state="disabled")

        threading.Thread(target=self.processar_geracao_exercicio, daemon=True).start()

    def processar_geracao_exercicio(self):
        print(f"[LLM] exercício: a gerar com {MODEL_NAME}...", flush=True)
        try:
            exercicio = self.gerar_texto_exercicio()
            print("[LLM] exercício: resposta recebida", flush=True)
        except Exception as e:
            print(f"[LLM] exercício: erro: {e!r}", flush=True)
            exercicio = f"Erro ao gerar exercício.\nDetalhes: {e}"
        self.root.after(0, lambda: self.finalizar_geracao_exercicio(exercicio))

    def finalizar_geracao_exercicio(self, exercicio):
        self.exercicio_atual = exercicio
        self.set_texto_widget(self.area_exercicio, exercicio)
        self.limpar_resposta_exercicio()
        self.set_texto_widget(self.area_feedback, "")

        self.adicionar_ao_historico("Agente", f"Novo exercício gerado:\n{exercicio}", tipo="exercicio")

        self.btn_gerar_exercicio.config(state="normal")
        self.btn_enviar.config(state="normal")
        self.btn_corrigir.config(state="normal")

        self.entrada_resposta_exercicio.focus_set()

    def corrigir_exercicio_evento(self, event):
        self.corrigir_exercicio()
        return "break"

    def corrigir_exercicio(self):
        if not self.garantir_usuario_ativo():
            return

        if not self.exercicio_atual:
            messagebox.showwarning("Atenção", "Gere um exercício antes de enviar uma resposta.")
            return

        resposta = self.entrada_resposta_exercicio.get("1.0", tk.END).strip()

        if not resposta:
            messagebox.showwarning("Atenção", "Digite sua resposta ao exercício.")
            return

        self.set_texto_widget(self.area_feedback, "Corrigindo resposta, aguarde...")

        self.btn_corrigir.config(state="disabled")
        self.btn_gerar_exercicio.config(state="disabled")
        self.btn_enviar.config(state="disabled")

        threading.Thread(
            target=self.processar_correcao_exercicio,
            args=(self.exercicio_atual, resposta),
            daemon=True
        ).start()

    def processar_correcao_exercicio(self, exercicio, resposta):
        print(f"[LLM] correção: a enviar para {MODEL_NAME}...", flush=True)
        try:
            feedback = self.corrigir_resposta_exercicio_llm(exercicio, resposta)
            print("[LLM] correção: resposta recebida", flush=True)
        except Exception as e:
            print(f"[LLM] correção: erro: {e!r}", flush=True)
            feedback = f"Erro ao corrigir exercício.\nDetalhes: {e}"
        self.root.after(0, lambda: self.finalizar_correcao_exercicio(resposta, feedback))

    def finalizar_correcao_exercicio(self, resposta_aluno, feedback):
        self.set_texto_widget(self.area_feedback, feedback)

        self.adicionar_ao_historico("Você", f"Resposta do exercício:\n{resposta_aluno}", tipo="exercicio")
        self.adicionar_ao_historico("Agente", f"Correção do exercício:\n{feedback}", tipo="exercicio")

        self.btn_corrigir.config(state="normal")
        self.btn_gerar_exercicio.config(state="normal")
        self.btn_enviar.config(state="normal")

        self.entrada_resposta_exercicio.focus_set()

    # --------------------------------------------------------
    # SALVAMENTO / EXPORTAÇÃO
    # --------------------------------------------------------

    def salvar_historico_manual(self):
        try:
            self.salvar_historico()
            messagebox.showinfo("Sucesso", f"Histórico salvo em {ARQUIVO_HISTORICO}.")
        except Exception as e:
            messagebox.showerror("Erro", f"Não foi possível salvar o histórico.\n\n{e}")

    def exportar_pdf(self):
        if not self.garantir_usuario_ativo():
            return

        if not REPORTLAB_OK:
            messagebox.showerror(
                "Dependência ausente",
                "A biblioteca reportlab não está instalada.\n"
                "Instale com: pip install reportlab"
            )
            return

        nome_base = self.perfil.get("nome", "usuario").replace(" ", "_")
        nome_arquivo = f"historico_{nome_base}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"

        itens_usuario = self.obter_historico_do_usuario_ativo()

        try:
            c = canvas.Canvas(nome_arquivo, pagesize=A4)
            largura, altura = A4
            y = altura - 40

            def escrever_linha(texto, fonte="Helvetica", tamanho=10):
                nonlocal y
                c.setFont(fonte, tamanho)
                c.drawString(40, y, texto)
                y -= 14

            escrever_linha("Relatório do Agente Tutor de Idiomas", "Helvetica-Bold", 14)
            escrever_linha(f"Data: {timestamp_completo()}")
            escrever_linha("")

            escrever_linha(f"Nome: {self.perfil.get('nome', '-')}")
            escrever_linha(f"E-mail: {self.perfil.get('email', '-')}")
            escrever_linha(f"Idioma de estudo: {self.perfil.get('idioma_estudo', '-')}")
            escrever_linha(f"Idioma preferido: {self.perfil.get('idioma_resposta', '-')}")
            escrever_linha(f"Nível: {self.perfil.get('nivel', '-')}")
            escrever_linha("")

            escrever_linha("Histórico:", "Helvetica-Bold", 12)
            escrever_linha("")

            if not itens_usuario:
                escrever_linha("Nenhum histórico encontrado para este usuário.")
            else:
                for item in itens_usuario:
                    bloco = (
                        f"[{item.get('timestamp_completo', '')}] "
                        f"{item.get('role', '')} ({item.get('tipo', '')}): "
                        f"{item.get('content', '')}"
                    )
                    linhas = quebrar_linhas_pdf(bloco, limite=95)

                    for linha in linhas:
                        if y < 50:
                            c.showPage()
                            y = altura - 40
                        escrever_linha(linha)

                    if y < 50:
                        c.showPage()
                        y = altura - 40
                    escrever_linha("")

            c.save()

            messagebox.showinfo("Sucesso", f"PDF exportado com sucesso:\n{nome_arquivo}")

        except Exception as e:
            messagebox.showerror("Erro", f"Não foi possível exportar o PDF.\n\n{e}")

    def limpar_tudo(self):
        if not self.garantir_usuario_ativo():
            return

        confirmar = messagebox.askyesno(
            "Confirmar limpeza",
            "Deseja realmente apagar o histórico do usuário ativo e limpar os campos?"
        )
        if not confirmar:
            return

        email_ativo = self.obter_email_ativo()

        self.historico = [
            item for item in self.historico
            if item.get("usuario_email") != email_ativo
        ]

        self.salvar_historico()
        self.exercicio_atual = None

        self.recarregar_chat()
        self.recarregar_exercicio()
        self.limpar_campo_mensagem()

        self.adicionar_sistema_chat("Histórico limpo com sucesso.")

    # --------------------------------------------------------
    # ENCERRAMENTO
    # --------------------------------------------------------


def main():
    root = tk.Tk()
    style = ttk.Style()

    try:
        style.theme_use("clam")
    except Exception:
        pass

    AgenteTutorIdiomasApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()