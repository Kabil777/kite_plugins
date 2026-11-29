"""Standalone Raycast-compatible math & natural language engine for the KITE Calculator plugin."""
import ast
from fractions import Fraction
import io
import math
import operator
import re
import tokenize

from .colors import ColorsEngine
from .currency import CurrencyEngine
from .datetime_calc import DateTimeEngine
from .finance import FinanceEngine
from .units import UnitsEngine

_s = None
_SYMPY_CHECKED = False


def _get_sympy():
    global _s, _SYMPY_CHECKED
    if not _SYMPY_CHECKED:
        _SYMPY_CHECKED = True
        try:
            import sympy as sym
            _s = sym
        except ImportError:
            _s = None
    return _s


_FINANCE_ENGINE = FinanceEngine()
_CURRENCY_ENGINE = CurrencyEngine()
_UNITS_ENGINE = UnitsEngine()
_DATETIME_ENGINE = DateTimeEngine()
_COLORS_ENGINE = ColorsEngine()

EXTENDED_MATH_FUNCTIONS = (
    'gcd', 'lcm', 'min', 'max', 'sum',
    'cot', 'sec', 'csc', 'acot', 'asec', 'acsc',
    'sinh', 'cosh', 'tanh', 'coth', 'sech', 'csch',
    'asinh', 'acosh', 'atanh', 'acoth', 'asech', 'acsch',
    'cbrt',
)

CIRCULAR_TRIG_FUNCTIONS = ('sin', 'cos', 'tan', 'cot', 'sec', 'csc')
INVERSE_TRIG_FUNCTIONS = ('asin', 'acos', 'atan', 'acot', 'asec', 'acsc')
TRIG_FUNCTIONS = CIRCULAR_TRIG_FUNCTIONS + INVERSE_TRIG_FUNCTIONS

BASE_MATH_FUNCTIONS = (
    'sqrt', 'sin', 'cos', 'tan', 'asin', 'acos', 'atan', 'log10', 'log', 'ln',
    'exp', 'abs', 'round', 'floor', 'ceil', 'factorial', 'solve', 'diff',
    'integrate', 'limit', 'simplify', 'factor', 'expand',
)
MATH_FUNCTIONS = tuple(dict.fromkeys(BASE_MATH_FUNCTIONS + EXTENDED_MATH_FUNCTIONS))

CURRENCY_PREFIX_RE = re.compile(r'^(?P<curr>\$|€|£|¥|₹|₽|₩|₪|₫|USD|EUR|GBP|JPY|CAD|AUD)\s*(?P<num>.*)$', re.I)
CURRENCY_SUFFIX_RE = re.compile(r'^(?P<num>.*?)\s*(?P<curr>\$|€|£|¥|₹|₽|₩|₪|₫|USD|EUR|GBP|JPY|CAD|AUD)$', re.I)

UNICODE_FRACTIONS = {
    (1, 2): '½', (1, 3): '⅓', (2, 3): '⅔', (1, 4): '¼', (3, 4): '¾',
    (1, 5): '⅕', (2, 5): '⅖', (3, 5): '⅗', (4, 5): '⅘', (1, 6): '⅙',
    (5, 6): '⅚', (1, 7): '⅐', (1, 8): '⅛', (3, 8): '⅜', (5, 8): '⅝',
    (7, 8): '⅞', (1, 9): '⅑', (1, 10): '⅒',
}


class IncompleteMathInput(ValueError):
    """An unfinished expression is not a notification-worthy typing error."""


def _math_gcd(*args):
    s = _get_sympy()
    if s is None:
        res = int(args[0]) if args else 0
        for a in args[1:]:
            res = math.gcd(res, int(a))
        return res
    if not args:
        return s.Integer(0)
    res = args[0]
    for a in args[1:]:
        res = s.gcd(res, a)
    return res


def _math_lcm(*args):
    s = _get_sympy()
    if s is None:
        res = int(args[0]) if args else 0
        for a in args[1:]:
            res = math.lcm(res, int(a))
        return res
    if not args:
        return s.Integer(0)
    res = args[0]
    for a in args[1:]:
        res = s.lcm(res, a)
    return res


def _math_sum(*args):
    if not args:
        s = _get_sympy()
        return s.Integer(0) if s else 0
    res = args[0]
    for a in args[1:]:
        res = res + a
    return res


def _math_min(*args):
    s = _get_sympy()
    if s is None:
        return min(args)
    return s.Min(*args) if len(args) > 1 else args[0]


def _math_max(*args):
    s = _get_sympy()
    if s is None:
        return max(args)
    return s.Max(*args) if len(args) > 1 else args[0]


def parse_shorthand_number(text: str) -> str:
    def _repl(match):
        num_str = match.group(1)
        suffix = match.group(2).lower()
        val = float(num_str) if '.' in num_str else int(num_str)
        mult = {'k': 1_000, 'm': 1_000_000, 'b': 1_000_000_000, 't': 1_000_000_000_000}[suffix]
        total = val * mult
        return str(int(total)) if isinstance(total, int) or total.is_integer() else str(total)

    return re.sub(r'(?<![a-zA-Z_])(\d+(?:\.\d+)?)([kmbtKMBT])\b', _repl, text)


def extract_currency(text: str):
    text = text.strip()
    m_pref = CURRENCY_PREFIX_RE.match(text)
    if m_pref:
        return m_pref.group('curr'), m_pref.group('num').strip()
    m_suff = CURRENCY_SUFFIX_RE.match(text)
    if m_suff:
        return m_suff.group('curr'), m_suff.group('num').strip()
    return '', text


def format_currency(curr: str, amount_str: str) -> str:
    if not curr:
        return amount_str
    if len(curr) == 1:
        return f"{curr}{amount_str}"
    return f"{curr} {amount_str}"


def format_number(val: float | int) -> str:
    if isinstance(val, int) or (isinstance(val, float) and val.is_integer()):
        return str(int(val))
    return f"{val:.6f}".rstrip('0').rstrip('.')


def int_to_base(n: int, base: int) -> str:
    if n < 0:
        return '-' + int_to_base(-n, base)
    if n == 0:
        return '0'
    digits = "0123456789abcdefghijklmnopqrstuvwxyz"
    res = []
    while n > 0:
        res.append(digits[n % base])
        n //= base
    return ''.join(reversed(res))


def preprocess_natural_math(query: str) -> str:
    q = query.strip()
    q = re.sub(r'\b(?:square\s+root\s+of|sqrt\s+of|square\s+root)\s+([a-zA-Z0-9_.\(\)]+)', r'sqrt(\1)', q, flags=re.I)
    q = re.sub(r'\b(?:cube\s+root\s+of|cbrt\s+of|cube\s+root)\s+([a-zA-Z0-9_.\(\)]+)', r'cbrt(\1)', q, flags=re.I)
    q = re.sub(r'\bto\s+the\s+power\s+of\b', '**', q, flags=re.I)
    q = re.sub(r'\bto\s+the\s+power\b', '**', q, flags=re.I)
    q = re.sub(r'\bpower\s+of\b', '**', q, flags=re.I)
    q = re.sub(r'(?<=[0-9a-zA-Z_\)])\s+power\s+(?=[0-9a-zA-Z_\(])', '**', q, flags=re.I)
    q = re.sub(r'\bplus\b', '+', q, flags=re.I)
    q = re.sub(r'\bminus\b', '-', q, flags=re.I)
    q = re.sub(r'\b(?:multiplied\s+by|times)\b', '*', q, flags=re.I)
    q = re.sub(r'\b(?:divided\s+by|over)\b', '/', q, flags=re.I)
    q = re.sub(r'\b(?:modulo|mod)\b', '%', q, flags=re.I)
    q = parse_shorthand_number(q)
    q = re.sub(r'[\$€£¥₹₽₩₪₫]', '', q)
    q = re.sub(
        r'^\s*(.+?)\s*([+-])\s*(\d+(?:\.\d+)?)\s*%\s*$',
        lambda m: f"({m.group(1)})*(1{'+' if m.group(2) == '+' else '-'}{m.group(3)}/100)",
        q,
    )
    q = re.sub(r'(\d+(?:\.\d+)?)\s*%(?!\s*[0-9a-zA-Z_\(])', r'(\1/100)', q)
    return q


def _math_tree(query: str):
    tokens = []
    balance = 0
    try:
        for token in tokenize.generate_tokens(io.StringIO(query).readline):
            if token.type in (tokenize.ENDMARKER, tokenize.NEWLINE, tokenize.NL) or token.string.isspace():
                continue
            if token.type not in (tokenize.NUMBER, tokenize.NAME, tokenize.OP):
                raise ValueError('Use numbers, known functions and arithmetic operators')
            if token.type == tokenize.OP and token.string not in ('+', '-', '*', '/', '%', '**', '(', ')', ','):
                raise ValueError('Unsupported math operator')
            balance += (token.string == '(') - (token.string == ')')
            if balance < 0:
                raise ValueError('Unexpected closing parenthesis')
            tokens.append((token.type, token.string))
    except tokenize.TokenError as error:
        if balance > 0:
            raise IncompleteMathInput('Finish the expression and close its parentheses') from error
        raise ValueError('Invalid math syntax') from error
    position, depth = 0, 0

    def peek():
        return tokens[position][1] if position < len(tokens) else ''

    def take():
        nonlocal position
        if position == len(tokens):
            raise IncompleteMathInput('Finish the expression')
        token = tokens[position]
        position += 1
        return token

    def closing():
        if not peek():
            raise IncompleteMathInput('Close the parenthesis')
        if take()[1] != ')':
            raise ValueError('Expected a closing parenthesis')

    def atom():
        nonlocal depth
        depth += 1
        if depth > 32:
            raise ValueError('Expression too complex')
        try:
            kind, text = take()
            if kind == tokenize.NUMBER:
                return ast.parse(text, mode='eval').body
            if text == '(':
                result = expression()
                closing()
                return result
            if kind != tokenize.NAME or text == 'r':
                raise ValueError('Expected a number, known name or function')
            if text not in MATH_FUNCTIONS:
                return ast.Name(id=text, ctx=ast.Load())
            arguments, radians = [], False
            if peek() == '(':
                take()
                while True:
                    arguments.append(expression())
                    if text in TRIG_FUNCTIONS and peek() == 'r':
                        take()
                        radians = True
                    if peek() != ',':
                        break
                    take()
                closing()
            else:
                if text == 'limit':
                    raise ValueError('Use parentheses for multi-argument functions')
                arguments.append(implicit())
            if text in TRIG_FUNCTIONS and peek() == 'r':
                take()
                radians = True
            return ast.Call(func=ast.Name(id=('_radian_' if radians else '') + text, ctx=ast.Load()),
                            args=arguments, keywords=[])
        finally:
            depth -= 1

    def power():
        left = atom()
        if peek() == '**':
            take()
            return ast.BinOp(left=left, op=ast.Pow(), right=unary())
        return left

    def unary():
        if peek() in ('+', '-'):
            sign = take()[1]
            return ast.UnaryOp(op=ast.USub() if sign == '-' else ast.UAdd(), operand=unary())
        return power()

    def implicit():
        left = unary()
        while position < len(tokens):
            kind, text = tokens[position]
            if (text == 'r' or not (kind in (tokenize.NUMBER, tokenize.NAME) or text == '(')
                    or kind == tokenize.NUMBER and tokens[position - 1][0] == tokenize.NUMBER):
                break
            left = ast.BinOp(left=left, op=ast.Mult(), right=unary())
        return left

    def product():
        left = implicit()
        operators = {'*': ast.Mult, '/': ast.Div, '%': ast.Mod}
        while peek() in operators:
            op = operators[take()[1]]()
            left = ast.BinOp(left=left, op=op, right=implicit())
        return left

    def expression():
        left = product()
        while peek() in ('+', '-'):
            op = ast.Add() if take()[1] == '+' else ast.Sub()
            left = ast.BinOp(left=left, op=op, right=product())
        return left

    result = expression()
    if position != len(tokens):
        if peek() == 'r':
            raise ValueError('Use r only as a trigonometric radian suffix')
        raise ValueError('Unexpected math input; check operators and parentheses')
    return ast.Expression(body=result)


def _calculate_ast_stdlib(query: str):
    """Stdlib fallback if SymPy is unavailable."""
    tree = _math_tree(query)
    if sum(1 for _ in ast.walk(tree)) > 100:
        raise ValueError('Expression too complex')
    functions = {
        'sqrt': math.sqrt, 'cbrt': math.cbrt,
        'sin': math.sin, 'cos': math.cos, 'tan': math.tan,
        'asin': math.asin, 'acos': math.acos, 'atan': math.atan,
        'cot': lambda x: 1.0 / math.tan(x),
        'sec': lambda x: 1.0 / math.cos(x),
        'csc': lambda x: 1.0 / math.sin(x),
        'acot': lambda x: math.atan(1.0 / x),
        'asec': lambda x: math.acos(1.0 / x),
        'acsc': lambda x: math.asin(1.0 / x),
        'sinh': math.sinh, 'cosh': math.cosh, 'tanh': math.tanh,
        'asinh': math.asinh, 'acosh': math.acosh, 'atanh': math.atanh,
        'log': math.log, 'ln': math.log, 'log10': math.log10, 'exp': math.exp,
        'abs': abs, 'floor': math.floor, 'ceil': math.ceil,
        'round': lambda number, digits=0: round(float(number), int(digits)) if int(digits) > 0 else round(float(number)),
        'factorial': lambda x: math.factorial(int(x)),
        'gcd': _math_gcd, 'lcm': _math_lcm, 'min': _math_min, 'max': _math_max, 'sum': _math_sum,
    }
    constants = {'pi': math.pi, 'e': math.e, 'tau': 2 * math.pi}
    binary = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
              ast.Div: operator.truediv, ast.Mod: operator.mod, ast.Pow: operator.pow}

    def value(node):
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
            return node.value
        if isinstance(node, ast.Name) and node.id in constants:
            return constants[node.id]
        if isinstance(node, ast.UnaryOp) and type(node.op) in (ast.UAdd, ast.USub):
            return -value(node.operand) if isinstance(node.op, ast.USub) else value(node.operand)
        if isinstance(node, ast.BinOp) and type(node.op) in binary:
            left, right = value(node.left), value(node.right)
            if isinstance(node.op, ast.Pow) and abs(right) > 1000:
                raise ValueError('Exponent must be within ±1000')
            return binary[type(node.op)](left, right)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and not node.keywords:
            name = node.func.id.removeprefix('_radian_')
            if name not in functions:
                raise ValueError('Function requires SymPy')
            args = [value(arg) for arg in node.args]
            if name in TRIG_FUNCTIONS:
                radians = node.func.id.startswith('_radian_')
                if name in CIRCULAR_TRIG_FUNCTIONS:
                    arg = args[0] if radians else math.radians(args[0])
                    return functions[name](arg)
                angle = functions[name](args[0])
                return angle if radians else math.degrees(angle)
            return functions[name](*args)
        raise ValueError('Unknown math name or unsupported syntax')

    result = value(tree.body)
    if not math.isfinite(result):
        raise ValueError('Undefined or infinite result')
    return format_number(result), ''


def _calculate_ast(query: str):
    """AST-allowlisted evaluator backed by SymPy when installed."""
    query = query.strip().removeprefix('=').strip()
    if not query:
        raise IncompleteMathInput('Enter a calculation')
    if len(query) > 256:
        raise ValueError('Math input must contain at most 256 characters')
    query = query.replace('×', '*').replace('÷', '/').replace('^', '**')
    query = re.sub(r'(\d+(?:\.\d+)?)\s*%\s+of\s+', r'(\1/100)*', query, flags=re.I)

    s = _get_sympy()
    if s is None:
        return _calculate_ast_stdlib(query)

    if query.count('=') == 1:
        left, right = query.split('=')
        query = f'solve(({left})-({right}))'
    tree = _math_tree(query)
    if sum(1 for _ in ast.walk(tree)) > 100:
        raise ValueError('Expression too complex')

    functions = {
        name: getattr(s, name) for name in (
            'sqrt', 'sin', 'cos', 'tan', 'asin', 'acos', 'atan', 'log', 'exp',
            'factorial', 'solve', 'diff', 'integrate', 'limit', 'simplify', 'factor', 'expand',
            'cbrt', 'cot', 'sec', 'csc', 'acot', 'asec', 'acsc',
            'sinh', 'cosh', 'tanh', 'coth', 'sech', 'csch',
            'asinh', 'acosh', 'atanh', 'acoth', 'asech', 'acsch',
        )
    }
    functions.update(
        ln=s.log,
        log10=lambda x: s.log(x, 10),
        round=lambda number, digits=0: (s.Integer(round(float(number))) if int(digits) <= 0 else s.Float(f"{round(float(number), int(digits)):g}")),
        abs=s.Abs, floor=s.floor, ceil=s.ceiling,
        gcd=_math_gcd, lcm=_math_lcm, min=_math_min, max=_math_max, sum=_math_sum,
    )
    constants = {'pi': s.pi, 'e': s.E, 'tau': 2 * s.pi, 'i': s.I}
    symbols = {name: s.Symbol(name) for name in ('x', 'y', 'z', 't')}
    binary = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
              ast.Div: operator.truediv, ast.Mod: operator.mod, ast.Pow: operator.pow}

    def value(node):
        if (isinstance(node, ast.Constant) and isinstance(node.value, (int, float))
                and not isinstance(node.value, bool)):
            if abs(node.value) > 1e100 or not math.isfinite(node.value):
                raise ValueError('Numeric literal too large')
            return s.Integer(node.value) if type(node.value) is int else s.Rational(str(node.value))
        if isinstance(node, ast.Name) and node.id in constants | symbols:
            return (constants | symbols)[node.id]
        if isinstance(node, ast.UnaryOp) and type(node.op) in (ast.UAdd, ast.USub):
            return value(node.operand) * (-1 if isinstance(node.op, ast.USub) else 1)
        if isinstance(node, ast.BinOp) and type(node.op) in binary:
            left, right = value(node.left), value(node.right)
            if isinstance(node.op, ast.Pow) and (not right.is_number or abs(right) > 1000):
                raise ValueError('Exponent must be numeric and within ±1000')
            return binary[type(node.op)](left, right)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and not node.keywords:
            name = node.func.id.removeprefix('_radian_')
            if name not in functions or not 1 <= len(node.args) <= 32:
                raise ValueError('Unknown function or invalid number of arguments')
            args = [value(arg) for arg in node.args]
            if name in TRIG_FUNCTIONS:
                if len(args) != 1:
                    raise ValueError('Trigonometric functions take one argument')
                radians = node.func.id.startswith('_radian_')
                if name in CIRCULAR_TRIG_FUNCTIONS:
                    is_rad = radians or (isinstance(args[0], s.Basic) and args[0].has(s.pi))
                    return functions[name](args[0] if is_rad else args[0] * s.pi / 180)
                angle = functions[name](args[0])
                return angle if radians else angle * 180 / s.pi
            if name == 'factorial' and (not args[0].is_Integer or not 0 <= args[0] <= 1000):
                raise ValueError('Factorial supports integers 0–1000')
            return functions[name](*args)
        raise ValueError('Unknown math name or unsupported syntax')

    result = value(tree.body)
    if isinstance(result, s.Basic) and result.has(s.zoo, s.oo, -s.oo, s.nan):
        raise ValueError('Undefined or infinite result')
    exact = str(result)
    if isinstance(result, s.Float) and '.' in exact and 'e' not in exact.lower():
        exact = exact.rstrip('0').rstrip('.')
    if len(exact) > 4000:
        raise ValueError('Result too large to display')
    approximation = ''
    if isinstance(result, s.Expr) and result.is_number and not (result.is_Integer or result.is_Float):
        approx_str = str(s.N(result, 12))
        if '.' in approx_str and 'e' not in approx_str.lower():
            approx_str = approx_str.rstrip('0').rstrip('.')
        approximation = approx_str
    return exact, approximation if approximation != exact else ''


def try_evaluate_numeric(expr: str) -> float | int | None:
    norm = preprocess_natural_math(expr)
    try:
        exact, _ = _calculate_ast(norm)
        if '/' in exact:
            num, denom = exact.split('/', 1)
            return float(num) / float(denom)
        return int(exact) if exact.isdigit() or (exact.startswith('-') and exact[1:].isdigit()) else float(exact)
    except Exception:
        pass
    return None


def evaluate_natural_query(query: str):
    clean = query.strip().removeprefix('=').strip()

    def eval_num(expr_str: str):
        return try_evaluate_numeric(expr_str)

    if _COLORS_ENGINE.can_handle(clean):
        c_res = _COLORS_ENGINE.handle(clean, eval_num)
        if c_res is not None:
            return c_res

    if _DATETIME_ENGINE.can_handle(clean):
        dt_res = _DATETIME_ENGINE.handle(clean, eval_num)
        if dt_res is not None:
            return dt_res

    if _FINANCE_ENGINE.can_handle(clean):
        f_res = _FINANCE_ENGINE.handle(clean, eval_num)
        if f_res is not None:
            return f_res

    if _CURRENCY_ENGINE.can_handle(clean):
        curr_res = _CURRENCY_ENGINE.handle(clean, eval_num)
        if curr_res is not None:
            return curr_res

    if _UNITS_ENGINE.can_handle(clean):
        u_res = _UNITS_ENGINE.handle(clean, eval_num)
        if u_res is not None:
            return u_res

    base_match = re.fullmatch(r'^(.*?)\s+(?:to|in)\s+base\s+(\d+)$', clean, re.I)
    if base_match:
        base = int(base_match.group(2))
        if 2 <= base <= 36:
            val = try_evaluate_numeric(base_match.group(1))
            if val is not None and (isinstance(val, int) or val.is_integer()):
                return int_to_base(int(val), base), f"base {base}"

    bin_match = re.fullmatch(r'^(?:(?:convert\s+)?(.*?)\s+(?:to|in)\s+(?:binary|bin)|bin(?:ary)?\s*\(\s*(.*?)\s*\))$', clean, re.I)
    if bin_match:
        val = try_evaluate_numeric(bin_match.group(1) or bin_match.group(2))
        if val is not None and (isinstance(val, int) or val.is_integer()):
            return bin(int(val)), f"base 2 ({int(val)})"

    hex_match = re.fullmatch(r'^(?:(?:convert\s+)?(.*?)\s+(?:to|in)\s+hex(?:adecimal)?|hex\s*\(\s*(.*?)\s*\))$', clean, re.I)
    if hex_match:
        val = try_evaluate_numeric(hex_match.group(1) or hex_match.group(2))
        if val is not None and (isinstance(val, int) or val.is_integer()):
            return hex(int(val)), f"base 16 ({int(val)})"

    oct_match = re.fullmatch(r'^(?:(?:convert\s+)?(.*?)\s+(?:to|in)\s+oct(?:al)?|oct\s*\(\s*(.*?)\s*\))$', clean, re.I)
    if oct_match:
        val = try_evaluate_numeric(oct_match.group(1) or oct_match.group(2))
        if val is not None and (isinstance(val, int) or val.is_integer()):
            return oct(int(val)), f"base 8 ({int(val)})"

    frac_match = re.fullmatch(r'^(.*?)\s+as\s+(?:(?:a\s+)?(mixed|improper)\s+)?fraction$', clean, re.I) or re.fullmatch(r'^(.*?)\s+as\s+(mixed|improper)$', clean, re.I)
    if frac_match:
        val = try_evaluate_numeric(frac_match.group(1))
        mode = (frac_match.group(2) or '').lower()
        if val is not None:
            frac = Fraction(str(val)).limit_denominator(100000)
            num, denom = frac.numerator, frac.denominator
            if denom == 1:
                return str(num), ""
            improper_str = f"{num}/{denom}"
            whole, rem = divmod(abs(num), denom)
            sign = '-' if num < 0 else ''
            u = UNICODE_FRACTIONS.get((rem, denom), f"{rem}/{denom}")
            mixed_str = f"{sign}{whole}" if rem == 0 else (f"{sign}{u}" if whole == 0 else f"{sign}{whole} {u}")
            if mode == 'mixed':
                return mixed_str, improper_str
            if mode == 'improper':
                return improper_str, mixed_str
            if rem != 0 and (rem, denom) in UNICODE_FRACTIONS:
                return mixed_str, improper_str
            return improper_str, (mixed_str if whole > 0 and rem > 0 else "")

    rel_match = re.fullmatch(r'^(.*?)\s+(?:as\s+(?:a\s+)?%|as\s+(?:a\s+)?percent)\s+of\s+(.*)$', clean, re.I) or re.fullmatch(r'^(.*?)\s+is\s+what\s+(?:%|percent)\s+of\s+(.*)$', clean, re.I)
    if rel_match:
        x_str, y_str = rel_match.group(1), rel_match.group(2)
    else:
        what_match = re.fullmatch(r'^what\s+(?:%|percent)\s+of\s+(.*?)\s+is\s+(.*)$', clean, re.I)
        x_str, y_str = (what_match.group(2), what_match.group(1)) if what_match else (None, None)

    if x_str is not None and y_str is not None:
        _, x_clean = extract_currency(x_str)
        _, y_clean = extract_currency(y_str)
        vx, vy = try_evaluate_numeric(x_clean), try_evaluate_numeric(y_clean)
        if vx is not None and vy is not None and vy != 0:
            pct_str = format_number((vx / vy) * 100) + '%'
            return pct_str, f"({format_number(vx)} / {format_number(vy)})"

    split_count = 1
    split_match = re.search(r'\s+(?:split\s+(?:between\s+|by\s+)?|between\s+)(\d+)\s*$', clean, re.I)
    if split_match:
        split_count = int(split_match.group(1))
        if split_count > 0:
            clean = clean[:split_match.start()].strip()

    tip_match = re.fullmatch(r'^(?:(\d+(?:\.\d+)?)\s*(?:%|\s*percent)?\s+tip\s+on\s+(.*)|tip\s+(\d+(?:\.\d+)?)\s*%\s+on\s+(.*))$', clean, re.I)
    if tip_match:
        pct_val = float(tip_match.group(1) or tip_match.group(3))
        curr, base_clean = extract_currency(tip_match.group(2) or tip_match.group(4))
        val = try_evaluate_numeric(base_clean)
        if val is not None:
            tip_amt = val * (pct_val / 100.0)
            total = val + tip_amt
            if split_count > 1:
                return f"{format_currency(curr, format_number(total / split_count))} each", f"total: {format_currency(curr, format_number(total))} (tip: {format_currency(curr, format_number(tip_amt))})"
            return format_currency(curr, format_number(total)), f"tip: {format_currency(curr, format_number(tip_amt))} · total: {format_currency(curr, format_number(total))}"

    off_match = re.fullmatch(r'^(\d+(?:\.\d+)?)\s*(?:%|\s*percent)?\s+(?:off|discount\s+on)\s+(.*)$', clean, re.I)
    if off_match:
        pct_val = float(off_match.group(1))
        curr, base_clean = extract_currency(off_match.group(2))
        val = try_evaluate_numeric(base_clean)
        if val is not None:
            disc = val * (pct_val / 100.0)
            final_val = val - disc
            if split_count > 1:
                return f"{format_currency(curr, format_number(final_val / split_count))} each", f"total: {format_currency(curr, format_number(final_val))} (saved {format_currency(curr, format_number(disc))})"
            return format_currency(curr, format_number(final_val)), f"{format_currency(curr, format_number(val))} - {format_currency(curr, format_number(disc))}"

    inc_match = re.fullmatch(r'^(\d+(?:\.\d+)?)\s*(?:%|\s*percent)?\s+(increase|decrease)\s+(?:on|from|of)\s+(.*)$', clean, re.I)
    if inc_match:
        pct_val, direction = float(inc_match.group(1)), inc_match.group(2).lower()
        curr, base_clean = extract_currency(inc_match.group(3))
        val = try_evaluate_numeric(base_clean)
        if val is not None:
            diff = val * (pct_val / 100.0)
            final_val = (val + diff) if direction == 'increase' else (val - diff)
            op = '+' if direction == 'increase' else '-'
            if split_count > 1:
                return f"{format_currency(curr, format_number(final_val / split_count))} each", f"total: {format_currency(curr, format_number(final_val))}"
            return format_currency(curr, format_number(final_val)), f"{format_currency(curr, format_number(val))} {op} {format_currency(curr, format_number(diff))}"

    tax_match = re.fullmatch(r'^(\d+(?:\.\d+)?)\s*(?:%|\s*percent)?\s+(?:tax|vat)\s+(?:on|in)\s+(.*)$', clean, re.I)
    if tax_match:
        pct_val, curr_expr = float(tax_match.group(1)), tax_match.group(2)
        curr, base_clean = extract_currency(curr_expr)
        val = try_evaluate_numeric(base_clean)
        if val is not None:
            tax = val * (pct_val / 100.0)
            total = val + tax
            if split_count > 1:
                return f"{format_currency(curr, format_number(total / split_count))} each", f"total: {format_currency(curr, format_number(total))} (tax: {format_currency(curr, format_number(tax))})"
            return format_currency(curr, format_number(total)), f"tax: {format_currency(curr, format_number(tax))} · total: {format_currency(curr, format_number(total))}"

    if split_count > 1:
        curr, base_clean = extract_currency(clean)
        val = try_evaluate_numeric(base_clean)
        if val is not None:
            return f"{format_currency(curr, format_number(val / split_count))} each", f"total: {format_currency(curr, format_number(val))}"

    round_match = re.fullmatch(r'^(?:round\s+)?(.*?)\s+to\s+(\d+)\s+places?$', clean, re.I)
    if round_match:
        val = try_evaluate_numeric(round_match.group(1))
        if val is not None:
            places = int(round_match.group(2))
            return format_number(round(val, places)), f"rounded to {places} {'place' if places == 1 else 'places'}"

    round_near_match = re.fullmatch(r'^(?:round\s+)?(.*?)\s+to\s+(?:the\s+)?nearest\s+(.*?)$', clean, re.I)
    if round_near_match:
        expr_str, near_str = round_near_match.group(1), round_near_match.group(2).strip().lower()
        named_steps = {
            'quarter': 0.25, 'half': 0.5, 'third': 1.0 / 3.0, 'fifth': 0.2,
            'tenth': 0.1, 'hundredth': 0.01, 'thousandth': 0.001,
            'integer': 1.0, 'whole': 1.0, 'whole number': 1.0,
            'five': 5.0, 'ten': 10.0, 'hundred': 100.0, 'thousand': 1000.0,
        }
        val = try_evaluate_numeric(expr_str)
        step = named_steps.get(near_str) or try_evaluate_numeric(near_str)
        if val is not None and step is not None and step != 0:
            return format_number(round(val / step) * step), f"nearest {near_str if near_str in named_steps else format_number(step)}"

    preprocessed = preprocess_natural_math(clean)
    if preprocessed != clean:
        curr, _ = extract_currency(clean)
        res = _calculate_ast(preprocessed)
        if curr and res:
            return format_currency(curr, res[0]), res[1]
        return res

    return None


def calculate(query: str):
    clean = query.strip().removeprefix('=').strip()
    if not clean:
        raise IncompleteMathInput('Enter a calculation')
    if len(clean) > 256:
        raise ValueError('Math input must contain at most 256 characters')

    try:
        natural_result = evaluate_natural_query(clean)
        if natural_result is not None:
            return natural_result
    except IncompleteMathInput:
        raise
    except Exception:
        pass

    try:
        return _calculate_ast(query)
    except IncompleteMathInput:
        raise
    except Exception:
        if _partial_conversion_lhs(clean):
            raise IncompleteMathInput('Incomplete conversion expression')
        raise


def _partial_conversion_lhs(clean: str) -> Optional[str]:
    for pat in (
        r'^(.+?[$€£¥₹₽₩₪₫₿])\s*[a-zA-Z]+(?:\s+[a-zA-Z]*)?$',
        r'^(.+?)\s+(?:t|to|i|in|a|as)(?:\s+[a-zA-Z]*)?$',
    ):
        m_conv = re.match(pat, clean, re.I)
        if m_conv:
            lhs = m_conv.group(1).strip()
            if lhs and lhs != clean:
                return lhs
    return None


def calculate_partial(query: str):
    """Best-effort evaluation for incomplete math expressions like '1+', '2+3*', or 'sqrt('."""
    clean = query.strip().removeprefix('=').strip()
    if not clean:
        return None
    if len(clean) > 256:
        raise ValueError('Math input must contain at most 256 characters')

    candidate = clean
    for _ in range(12):
        stripped = candidate.rstrip()
        # Drop dangling binary/prefix punctuation at the cursor end
        trimmed = stripped.rstrip('+-*/^%×÷,.(\t ')
        if trimmed == stripped and trimmed.count('(') > trimmed.count(')'):
            trimmed = trimmed + (')' * (trimmed.count('(') - trimmed.count(')')))
        if not trimmed or trimmed == candidate and stripped == candidate:
            if trimmed.count('(') > trimmed.count(')'):
                trimmed = trimmed + (')' * (trimmed.count('(') - trimmed.count(')')))
            elif trimmed == candidate:
                break
        candidate = trimmed
        try:
            return calculate(candidate)
        except Exception:
            # Strip trailing incomplete token after trimming parens/ops if needed
            candidate = candidate.rstrip(')')
            if not candidate:
                break
    lhs = _partial_conversion_lhs(clean)
    if lhs:
        try:
            return calculate(lhs)
        except Exception:
            pass
    return ('…', '')


def math_like(query: str) -> bool:
    query = query.strip()
    q_low = query.lower()
    return bool(
        query.startswith('=')
        or re.search(r'\d\s*[-+*/^%=×÷]|[-+*/^%=×÷]\s*\d', query)
        or re.match(r'(?:' + '|'.join(MATH_FUNCTIONS) + r')(?=\s|\(|$)', query)
        or re.search(r'\b[xyzt]\s*[-+*/^=]|\d\s*(?:pi|tau|[eixyzt])\b|\d\s*\(', query)
        or re.search(r'\d\s+(?:' + '|'.join(MATH_FUNCTIONS) + r')(?=\s|\(|$)', query)
        or re.fullmatch(r'(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?|pi|e|tau|i', query)
        or re.search(r'\b(?:square\s+root|sqrt\s+of|cube\s+root|cbrt\s+of)\b', query, re.I)
        or re.search(r'\b\d+(?:\.\d+)?\s*(?:%|\s*percent)?\s*(?:of|off|tip|discount|increase|decrease|tax|vat)\b', query, re.I)
        or re.search(r'\b\d+(?:\.\d+)?\s*(?:tip\s+on|discount\s+on)\b', query, re.I)
        or re.search(r'\b(?:as\s+(?:a\s+)?%|is\s+what\s+(?:%|percent)|what\s+(?:%|percent)\s+of)\b', query, re.I)
        or re.search(r'\b\d+(?:\.\d+)?\s+(?:plus|minus|times|multiplied\s+by|divided\s+by|modulo|mod|over|power|to\s+the\s+power(?:\s+of)?)\s+\d', query, re.I)
        or re.search(r'\b\d+(?:\.\d+)?[kmbtKMBT]\s*[-+*/^%=×÷]|[-+*/^%=×÷]\s*\d+(?:\.\d+)?[kmbtKMBT]\b', query)
        or re.search(r'[\$€£¥₹₽₩₪₫]\s*\d+', query)
        or re.search(r'\b(?:as\s+(?:mixed\s+|improper\s+)?fraction|as\s+mixed|as\s+improper)\b', query, re.I)
        or re.search(r'\b(?:to|in)\s+base\s+\d+\b', query, re.I)
        or re.search(r'\b(?:to|in)\s+(?:hex|binary|octal)\b', query, re.I)
        or re.search(r'\bround\s+.*\s+to\s+(?:\d+\s+places?|nearest)', query, re.I)
        or re.search(r'\bto\s+(?:the\s+)?nearest\s+\w+', query, re.I)
        or re.search(r'\b(?:split\s+(?:between\s+|by\s+)?|between\s+)\d+\b', query, re.I)
        or re.match(r'^#(?:[0-9a-fA-F]{3,4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$', query)
        or re.search(r'\b(?:contrast\s+.*?\s+on|at\s+\d+(?:\.\d+)?%\s*$|lighten|darken|saturate|desaturate|invert|complementary|mix\s+.*?\s+and|as\s+(?:rgb|rgba|hex|hsl|hsla|oklch|cmyk))\b', query, re.I)
        or re.search(r'\b(?:hue|saturation|lightness|luminance)\s+of\b', query, re.I)
        or re.search(r'\b(?:transfer\s+.*?\s+at|\d+:\d+\s*min/(?:mile|mi|km|k)|\d+\s*(?:rem|em|px)\s+(?:in|to|as)\s+(?:rem|em|px)|\d+\s*[\'′]\s*\d+|(?:molar\s+mass|molecular\s+(?:weight|mass))\s+of|speed\s+of\s+(?:light|sound)|standard\s+gravity|planck\s+constant|avogadro\s+constant|boltzmann\s+constant|gravitational\s+constant)\b', query, re.I)
        or re.search(r'\b\d+(?:\.\d+)?\s*[a-zA-Z°\'\"²³/]+\s+(?:in|to|as)\s+[a-zA-Z°\'\"²³/]+', query, re.I)
        or re.search(r'\b(?:usd|eur|gbp|jpy|inr|btc|eth|sol)\s*\d|\d+\s*[kmbtKMBT]?\s*(?:usd|eur|gbp|jpy|inr|btc|eth|sol)\b', query, re.I)
        or re.search(r'\b[a-gA-G][#b]?-?\d+\s+to\s+hz\b', query, re.I)
        or q_low in ('now', 'today', 'tomorrow', 'yesterday', 'time')
        or re.search(r'\b(?:time\s+in|now\s+in|time\s+diff|diff|days\s+between)\s+[a-zA-Z0-9]', query, re.I)
        or re.search(r'\b\d+(?::\d+)?\s*(?:am|pm)?\s+[a-zA-Z]+\s+(?:in|to)\s+[a-zA-Z]', query, re.I)
        or re.search(r'\b(?:days\s+(?:until|since|left)|workdays\s+left|workhours\s+in|\d+h\s+in\s+workdays|week\s+\d+\s+\d{4})\b', query, re.I)
        or re.search(r'\b\d+\s+(?:days?|weeks?|wks?|months?|years?|hrs?|hours?|mins?|minutes?)\s+(?:ago|from\s+(?:now|today))\b', query, re.I)
        or re.search(r'\b(?:in\s+\d+\s+(?:days?|weeks?|months?|years?)|(?:today|tomorrow|yesterday|mon(?:day)?|tue(?:sday)?|wed(?:nesday)?|thu(?:rsday)?|fri(?:day)?|sat(?:urday)?|sun(?:day)?)\s*[+-]\s*\d+)\b', query, re.I)
        or re.search(r'\b(?:to\s+timespan|to\s+mixed|\d+\s+months\s+in\s+years|from\s+\d{9,10}\s+to\s+\d{9,10})\b', query, re.I)
        or re.match(r'^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$', query)
        or re.search(r'\bat\s+\d+(?:\.\d+)?%\s+for\s+\d+', query, re.I)
        or re.search(r'\b\d+(?:\.\d+)?%\s+(?:vat|tax)\s+in\b', query, re.I)
    )
