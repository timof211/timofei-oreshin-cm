import pytest
from src.translator import Tokenizer, Parser


def compile_lang(source):
    tokens = Tokenizer(source).get_tokens()
    parser = Parser(tokens)
    return parser.parse()


def test_basic_math():
    src = """
    a: 10.0;
    b: 5.0;
    c: $(a + b * 2.0);
    """
    res = compile_lang(src)
    assert "a = 10.0" in res
    assert "b = 5.0" in res
    assert "c = 20.0" in res


def test_functions():
    src = """
    a: 16.0;
    b: 25.0;
    m: $(min(a, b));
    s: $(sqrt(a));
    """
    res = compile_lang(src)
    assert "m = 16.0" in res
    assert "s = 4.0" in res


def test_arrays_and_nesting():
    src = """
    x: 1.0;
    arr_a: [ 1.0 2.0 ];
    arr_b: [ $(x + 1.0) [ 3.0 4.0 ] ];
    """
    res = compile_lang(src)
    assert "arr_a = [1.0, 2.0]" in res
    assert "arr_b = [2.0, [3.0, 4.0]]" in res


def test_syntax_error():
    src = "a: 1.0"
    with pytest.raises(SyntaxError):
        compile_lang(src)
