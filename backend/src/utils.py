"""
Funções utilitárias para validação de dados.
"""
import re
from datetime import datetime


def validar_cpf(cpf: str) -> bool:
    """
    Valida CPF brasileiro.
    
    Args:
        cpf: CPF a validar (pode ter formatação ou não)
        
    Returns:
        True se CPF válido, False caso contrário
    """
    if not cpf:
        return False
    
    # Remove caracteres não numéricos
    numeros = re.sub(r'[^0-9]', '', cpf)
    
    # Verifica se tem 11 dígitos
    if len(numeros) != 11:
        return False
    
    # Verifica se todos os dígitos são iguais (ex: 111.111.111-11)
    if numeros == numeros[0] * 11:
        return False
    
    # Calcula primeiro dígito verificador
    soma = 0
    for i in range(9):
        soma += int(numeros[i]) * (10 - i)
    primeiro_digito = (soma * 10 % 11) % 10
    
    # Calcula segundo dígito verificador
    soma = 0
    for i in range(10):
        soma += int(numeros[i]) * (11 - i)
    segundo_digito = (soma * 10 % 11) % 10
    
    # Verifica se os dígitos calculados conferem
    return int(numeros[9]) == primeiro_digito and int(numeros[10]) == segundo_digito


def validar_email(email: str) -> bool:
    """
    Valida formato de email.
    
    Args:
        email: Email a validar
        
    Returns:
        True se email válido, False caso contrário
    """
    if not email:
        return False
    
    # Padrão básico: algo@dominio.extensão
    padrao = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    
    email = email.strip().lower()
    
    if not re.match(padrao, email):
        return False
    
    # Verifica tamanhos
    if len(email) < 5 or len(email) > 254:
        return False
    
    # Verifica parte local (antes do @)
    local = email.split('@')[0]
    if len(local) > 64:
        return False
    
    return True


def normalizar_cpf(cpf: str) -> str:
    """
    Remove formatação do CPF, retornando apenas números.
    
    Args:
        cpf: CPF formatado ou não
        
    Returns:
        CPF com apenas dígitos
    """
    return re.sub(r'[^0-9]', '', cpf)


def formatar_cpf(cpf: str) -> str:
    """
    Formata CPF no padrão XXX.XXX.XXX-XX.
    
    Args:
        cpf: CPF apenas com dígitos
        
    Returns:
        CPF formatado
    """
    numeros = normalizar_cpf(cpf)
    if len(numeros) == 11:
        return f"{numeros[:3]}.{numeros[3:6]}.{numeros[6:9]}-{numeros[9:]}"
    return cpf


def validar_ano_letivo(ano: int) -> bool:
    """
    Valida se ano é um ano letivo válido.
    
    Args:
        ano: Ano a validar
        
    Returns:
        True se ano válido (>= 2000 e até +2 anos no futuro)
    """
    if not isinstance(ano, int):
        return False
    
    ano_atual = datetime.now().year
    
    if ano < 2000:
        return False
    
    if ano > ano_atual + 2:
        return False
    
    return True


UF_BRASILEIRAS = frozenset({
    "AC", "AL", "AP", "AM", "BA", "CE", "DF", "ES", "GO",
    "MA", "MT", "MS", "MG", "PA", "PB", "PR", "PE", "PI",
    "RJ", "RN", "RS", "RO", "RR", "SC", "SP", "SE", "TO",
})


def normalizar_cep(cep: str) -> str:
    """Remove caracteres não numéricos de um CEP brasileiro."""
    return re.sub(r"[^0-9]", "", cep or "")


def validar_cep(cep: str) -> bool:
    """Valida se o CEP possui exatamente 8 dígitos numéricos."""
    return len(normalizar_cep(cep)) == 8


def validar_uf(uf: str) -> bool:
    """Valida sigla de Unidade Federativa brasileira."""
    if not uf or not isinstance(uf, str):
        return False
    return uf.strip().upper() in UF_BRASILEIRAS


def normalizar_telefone(telefone: str) -> str:
    """Remove caracteres não numéricos de um telefone brasileiro (descartando DDI +55 quando presente)."""
    digits = re.sub(r"[^0-9]", "", telefone or "")
    if len(digits) in (12, 13) and digits.startswith("55"):
        digits = digits[2:]
    return digits


def validar_telefone_br(telefone: str) -> bool:
    """Valida telefone fixo (10 dígitos) ou celular (11 dígitos) brasileiro com DDD válido."""
    if not telefone or not isinstance(telefone, str):
        return False
    digits = normalizar_telefone(telefone)
    if len(digits) not in (10, 11):
        return False
    if digits == digits[0] * len(digits):
        return False
    ddd = int(digits[:2])
    if ddd < 11 or ddd > 99 or digits[0] == "0" or digits[1] == "0":
        return False
    if len(digits) == 11 and digits[2] != "9":
        return False
    return True


def formatar_telefone_br(telefone: str) -> str:
    """Formata telefone brasileiro para (DD) 99999-9999 ou (DD) 9999-9999."""
    digits = normalizar_telefone(telefone)
    if len(digits) == 11:
        return f"({digits[:2]}) {digits[2:7]}-{digits[7:]}"
    if len(digits) == 10:
        return f"({digits[:2]}) {digits[2:6]}-{digits[6:]}"
    return telefone or ""


def validar_data_nascimento_iso(data_iso: str) -> bool:
    """Valida data no formato YYYY-MM-DD, garantindo que não esteja no futuro."""
    if not data_iso or not isinstance(data_iso, str):
        return False
    try:
        parsed = datetime.strptime(data_iso.strip(), "%Y-%m-%d").date()
    except ValueError:
        return False
    hoje = datetime.now().date()
    return parsed >= datetime(1900, 1, 1).date() and parsed <= hoje


def validar_matricula_aluno(registration: str) -> bool:
    """Verifica se a matrícula segue o prefixo oficial de estudantes (ALU-AAAA-NNNNNN)."""
    if not registration or not isinstance(registration, str):
        return False
    return bool(re.match(r"^ALU-\d{4}-\d{6}$", registration.strip().upper()))


def validar_matricula_funcionario(registration: str) -> bool:
    """Verifica se a matrícula segue o prefixo oficial de funcionários (FUN-AAAA-NNNNNN)."""
    if not registration or not isinstance(registration, str):
        return False
    return bool(re.match(r"^FUN-\d{4}-\d{6}$", registration.strip().upper()))


def validar_data_iso(data_iso: str) -> bool:
    """Valida data no formato YYYY-MM-DD (calendário válido)."""
    if not data_iso or not isinstance(data_iso, str):
        return False
    try:
        datetime.strptime(data_iso.strip(), "%Y-%m-%d")
        return True
    except ValueError:
        return False


def validar_horario_hhmm(horario: str) -> bool:
    """Valida horário no formato 24h HH:MM (00:00 a 23:59)."""
    if not horario or not isinstance(horario, str):
        return False
    match = re.match(r"^(\d{2}):(\d{2})$", horario.strip())
    if not match:
        return False
    hh, mm = int(match.group(1)), int(match.group(2))
    return 0 <= hh <= 23 and 0 <= mm <= 59

