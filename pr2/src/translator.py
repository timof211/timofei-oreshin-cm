import sys
import re
import math
import argparse

class Tokenizer:
    def __init__(self, text):
        self.tokens = []
        token_specs = [
            ('COMMENT', r'//.*'),
            ('NUMBER', r'\d+\.\d+'),
            ('ID', r'[_a-z]+'),
            ('LBRACKET', r'\['),
            ('RBRACKET', r'\]'),
            ('COLON', r':'),
            ('SEMICOLON', r';'),
            ('DOLLAR', r'\$'),
            ('LPAREN', r'\('),
            ('RPAREN', r'\)'),
            ('PLUS', r'\+'),
            ('MINUS', r'-'),
            ('MUL', r'\*'),
            ('DIV', r'/'),
            ('COMMA', r','),
            ('SKIP', r'[ \t\n]+')   
        ]
        tok_regex = '|'.join('(?P<%s>%s)' % pair for pair in token_specs)
        for mo in re.finditer(tok_regex, text):
            kind = mo.lastgroup
            value = mo.group()
            if kind in ('SKIP', 'COMMENT'):
                continue
            self.tokens.append((kind, value))
        self.tokens.append(('EOF', ''))

    def get_tokens(self):
        return self.tokens

class Parser:
    def __init__(self, tokens):
        self.tokens = tokens
        self.pos = 0
        self.symbols = {}
        self.toml_lines = []

    def peek(self):
        if self.pos < len(self.tokens):
            return self.tokens[self.pos]
        else:
            return ('EOF', '')

    def next_token(self):
        tok = self.peek()
        self.pos += 1
        return tok

    def expect(self, kind):
        tok = self.next_token()
        if tok[0] != kind:
            raise SyntaxError(
                f"Ожидался {kind}, получен {tok[0]} ('{tok[1]}') \
                    на позиции {self.pos}")
        return tok[1]

    def parse(self):
        while self.peek()[0] != 'EOF':
            self.parse_statement()
        return self.toml_lines

    def parse_statement(self):
        name = self.expect('ID')
        self.expect('COLON')
        value = self.parse_value()
        self.expect('SEMICOLON')
        
        self.symbols[name] = value
        self.toml_lines.append(f"{name} = {self.format_toml_value(value)}")

    def parse_value(self):
        tok_kind, tok_val = self.peek()
        
        if tok_kind == 'NUMBER':
            self.next_token()
            return float(tok_val)
            
        elif tok_kind == 'LBRACKET':
            self.next_token()
            arr = []
            while (self.peek()[0] != 'RBRACKET'):
                arr.append(self.parse_value())
            self.expect('RBRACKET')
            return arr
            
        elif tok_kind == 'DOLLAR':
            self.next_token()
            self.expect('LPAREN')
            val = self.parse_expr()
            self.expect('RPAREN')
            return val
            
        elif tok_kind == 'ID':
            self.next_token()
            if tok_val in self.symbols:
                return self.symbols[tok_val]
            raise SyntaxError(f"Неизвестная переменная: {tok_val}")
            
        else:
            raise SyntaxError(f"Неожиданный токен: {tok_kind} ('{tok_val}')")

    def parse_expr(self):
        left = self.parse_term()
        while self.peek()[0] in ('PLUS', 'MINUS'):
            op = self.next_token()[1]
            right = self.parse_term()
            if op == '+': left += right
            elif op == '-': left -= right
        return left

    def parse_term(self):
        left = self.parse_factor()
        while self.peek()[0] in ('MUL', 'DIV'):
            op = self.next_token()[1]
            right = self.parse_factor()
            if op == '*': left *= right
            elif op == '/': 
                if right == 0: raise ZeroDivisionError("Деление на ноль")
                left /= right
        return left

    def parse_factor(self):
        tok_kind, tok_val = self.peek()
        if tok_kind == 'NUMBER':
            self.next_token()
            return float(tok_val)
        elif tok_kind == 'ID':
            self.next_token()
            if tok_val in self.symbols:
                return self.symbols[tok_val]
            if tok_val in ('min', 'sqrt'):
                self.expect('LPAREN')
                args = []
                if self.peek()[0] != 'RPAREN':
                    args.append(self.parse_expr())
                    while self.peek()[0] == 'COMMA':
                        self.next_token()
                        args.append(self.parse_expr())
                self.expect('RPAREN')
                
                if tok_val == 'min':
                    return min(args)
                elif tok_val == 'sqrt':
                    return math.sqrt(args[0])
            raise SyntaxError(f"Неизвестный идентификатор: {tok_val}")
        elif tok_kind == 'LPAREN':
            self.next_token()
            val = self.parse_expr()
            self.expect('RPAREN')
            return val
        else:
            raise SyntaxError(
                f"Ожидалось число, переменная или функция, \
                    получен {tok_kind}")

    def format_toml_value(self, val):
        if isinstance(val, list):
            return "[" + ", ".join(
                self.format_toml_value(v) for v in val) + "]"
        return str(val)

def main():
    parser = argparse.ArgumentParser(description=
    "Транслятор учебного конфигурационного языка в TOML.")
    parser.add_argument("output_file", help=
    "Путь к выходному файлу в формате TOML")
    args = parser.parse_args()

    input_text = sys.stdin.read()

    try:
        tokenizer = Tokenizer(input_text)
        parser = Parser(tokenizer.get_tokens())
        toml_lines = parser.parse()
        
        with open(args.output_file, 'w', encoding='utf-8') as f:
            f.write("\n".join(toml_lines) + "\n")
            
    except SyntaxError as e:
        print(f"Синтаксическая ошибка: {e}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"Ошибка трансляции: {e}", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()