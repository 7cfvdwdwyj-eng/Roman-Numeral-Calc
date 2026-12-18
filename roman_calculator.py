
#TODO:
#2. add history
#3. add sqrt, powers


#imports
from dataclasses import dataclass
from fractions import Fraction
import tkinter as tk
import tkinter.font as tkfont



# look up tables
# Ordered list with roman pairs, largest first so the conversion always uses the biggest numeral that fits
INT_ROMAN = [
    (1000, "M"), (900, "CM"), (500, "D"), (400, "CD"),
    (100, "C"), (90, "XC"), (50, "L"), (40, "XL"),
    (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I"),
]

# maps each numeral to its value, used by from_roman to check if numerals are valid and to look up values when totaling
ROMAN_SYMBOLS = {'I': 1, 'V': 5, 'X': 10, 'L': 50, 'C': 100, 'D': 500, 'M': 1000}


class RomanError(ValueError):
    pass

# numeral converting core

#Converts numbers into Roman numerals 
def to_roman(number):
    # this checks that the numbers used fit in the valid range, this excludes N as that is not a number in this case whereas later N can be displayed when needed
    if not 1 <= number <= 3999:
        raise RomanError('This calculator only works between 1 and 3999 inclusive as this is how traditional roman numbers worked')
    
    parts = []
    #this works through INT_ROMAN from largest to smallest. For each numeral it
    #keeps adding it to parts while its value is less than or equal to what's left,
    #subtracting it each time, then moves on to the next smaller numeral. 
    for value, symbol in INT_ROMAN:
        while number >= value:
            parts.append(symbol)
            number -= value
            
    return ''.join(parts)



def from_roman(text):
    # these check if there is anything given and that it is a numeral
    if not text:
        raise RomanError('Empty numeral')
    for ch in text:
        if ch not in ROMAN_SYMBOLS:
            raise RomanError(f'{ch} is not a Roman numeral symbol')
        
    total = 0
    for i, ch in enumerate(text):
        # looks for the symbol and gets its value 
        value = ROMAN_SYMBOLS[ch] 
        # this gets the next value of the numeral in the complete numeral
        next_value = ROMAN_SYMBOLS[text[i + 1]] if i + 1 < len(text) else 0 
        # checks if its a roman pair, if it is it subtracts value if not it adds value
        total += - value if value < next_value else value 
    
    # this ensures that the order of the numeral is correct, if it isnt it suggests what it should be from what the converter just calculated it to be 
    if to_roman(total) != text:
        raise RomanError(f'{text} is not proper syntax (did you mean {to_roman(total)})')
    return total


# arithmetic engine

@dataclass(frozen=True)
class Token:
    """One piece of the input: a numeral, an operator, a bracket or END."""
    kind: str                      
    text: str                      
    value: Fraction | None = None


class CalcError(Exception):
    pass
class CalcSyntaxError(CalcError):
    """The input isn't a valid expression (bad numeral, missing bracket...)."""
    pass
class CalcMathError(CalcError):
    """The expression is valid but the maths can't be done or shown."""
    pass


OPERATORS = {'+': '+', '-': '-', '−': '-', '*': '*', '×': '*', '/': '/', '÷': '/'}


def tokenise(text):
    tokens, pos = [], 0
    while pos < len(text):
        #gets the current character
        ch = text[pos]
        # if ch is whitespace move on
        if ch.isspace():
            pos += 1
        
        # if ch is a numeral
        elif ch in 'IVXLCDM':
            end = pos 
            # scans forward until no longer a numeral
            while end < len(text) and text[end] in 'IVXLCDM':
                end += 1
            # convert RomanError into a CalcSyntaxError so the GUI except CalcError also catches bad numerals
            try:
                value = Fraction(from_roman(text[pos:end])) # stores as fraction so X/III * III = X. avoids int or float division
            except RomanError as exc:
                raise CalcSyntaxError(str(exc)) from None
            tokens.append(Token('NUM', text[pos:end], value))
            # move pos past the numerals  just read
            pos = end
        
        # if ch is an operator or bracket or N, add to the list and move on
        elif ch == 'N':
            tokens.append(Token('NUM', ch, Fraction(0)))
            pos += 1
        elif ch in OPERATORS:
            tokens.append(Token('OP', OPERATORS[ch]))
            pos += 1
        elif ch == '(':
            tokens.append(Token('LBRACKET', ch))
            pos += 1
        elif ch == ')':
            tokens.append(Token('RBRACKET', ch))
            pos += 1
        # if none of the above apply raise error 
        else:
            raise CalcSyntaxError(f"unexpected character '{ch}'")
    # END marks the end of the input, means parser doesnt read past the list
    # also helps find expressions that end too early (V+) or hvge leftovers (V I)
    tokens.append(Token('END', ''))
    return tokens



class Parser:
    def __init__(self, tokens):
        self.tokens, self.pos = tokens, 0
        
    # gets and returns the current token
    def peek(self):
        return self.tokens[self.pos]
    
    # gets, returns then moves onto the next token 
    def advance(self):
        token = self.peek()
        if token.kind != 'END':
            self.pos += 1
        return token
    
    # checks if the entry is an operator
    def op_is(self, *ops):
        token = self.peek()
        if token.kind == 'OP' and token.text in ops:
            return True
        return False
    
    # handles + & -. gets each side from term(), so * and / are done first to comply with bodmas
    # the loops works from left to right, e.g. X-III-II = V
    def expr(self):
        value = self.term()
        while self.op_is('+', '-'):
            symbol = self.advance().text
            rhs = self.term()
            value = value + rhs if symbol == '+' else value - rhs
        return value
    
    # handles multiplication and division. gets each side from unary(), which deals with minus signs 
    # and through atom, numerals and brackets too meaning -V*II and (I+I)*V both work
    # the loop works from left to right, e.g. C/X/V = (C/X)/V = II
    def term(self):
        value = self.unary()
        while self.op_is('*', '/'):
            symbol = self.advance().text
            rhs = self.unary()
            # block division by zero
            if rhs == 0 and symbol == '/':
                raise CalcMathError("You have divided by N, unfortunately math doesn't like this")
            value = value * rhs if symbol == '*' else value / rhs
        return value
    
    # deals with negative numbers allowing for -V + VII = II to work
    def unary(self):
        if self.op_is('-'):
            self.advance()
            # calls itself so --V works, and if there's no minus it hands it over to atom() 
            value = self.unary()
            return -value
        return self.atom()
    
    def atom(self):
        token = self.peek()
        # if token is a num move on and return its value
        if token.kind == 'NUM':
            self.advance()
            return token.value
        
        # if the token is a left bracket, move to the next token. Get the expression that's inside it, then check if bracket is closed
        # if closed move on if not run error message
        elif token.kind == 'LBRACKET':
            self.advance()
            # runs full parser on the internals of the brackets, this means that any nested brackets still get solved first and bodmas is protected
            inner = self.expr()
            closing = self.peek()
            if closing.kind != 'RBRACKET':
                raise CalcSyntaxError("You haven't closed the bracket")
            self.advance()
            return inner
        # makes sure that there are no double operators (*/), starting operators (*V-II), empty brackets and that it doesn't end too soon
        else:
            if token.kind == 'END':
                raise CalcSyntaxError('The expression ends too soon')
            raise CalcSyntaxError(f"Expected a numeral or '(' but found '{token.text}'")


# runs the calculation and raises the relevant errors
def evaluate(text):
    tokens = tokenise(text)
    # only the END token means the input is empty
    if len(tokens) <= 1:         
        raise CalcSyntaxError("Nothing to calculate")
    parser = Parser(tokens)
    result = parser.expr()
    # anything left before END is extra input,
    # e.g. two numerals with no operator (V I) or a stray bracket (V + I))
    leftover = parser.peek()
    if leftover.kind != 'END':
        if leftover.kind == 'NUM':
            raise CalcSyntaxError("Please place an operator between these numerals")
        else:
            raise CalcSyntaxError(f"Unexpected '{leftover.text}'")
    return result


# turns it into what is displayed
def format_result(value):
    # handles numbers too big, negative, fractions or equalling 0
    if value < 0:
        raise CalcMathError("Value is negative")
    if value == 0:
        return "N"
    if value > 3999:
        raise CalcMathError("Value is too large")
    if value.denominator != 1:
        raise CalcMathError("Fractions not supported")
    # takes the whole number out of the fraction and returns it as a numeral
    whole = value.numerator
    return to_roman(whole)


# A function for the GUI to call: works out the exact value, then formats it as a numeral
def calculate(text):
    value = evaluate(text)
    return format_result(value)


# allows for tests to be done without the gui opening 
class CalcState:
    def __init__(self):
        # sets the initial values
        self.expression = ''
        self.error = None 
        self.result = '' 
        
    # sets the limits on button and keyboard inputs
    def can_press(self, key):
        allowed = ['I', 'V', 'X', 'L', 'C', 'D', 'M', '+', '-', '/', '*', '=', '(', ')', '÷', 'AC', '⌫', '×']
        return key in allowed
    
    # handles what buttons do        
    def press(self, key):
        # ignores any not allowed inputs
        if not self.can_press(key):
            return
        
        # clears everything
        if key == 'AC':
            self.expression = ''
            self.result = ''
            self.error = None
            
        # deletes last character & and clears errors
        elif key == '⌫':
            self.expression = self.expression[:-1]
            self.error = None
            
        # if the input is finished calculate the answer, if there is an error it stores it 
        elif key == '=':
            try:
                self.result = calculate(self.expression)
                self.error = None
            except CalcError as e:
                self.error = str(e) 
                self.result = ''
        # adds the key to the expression
        else: 
            self.expression += key

# tests
# only runs when this file is run directly, not when imported
if __name__ == '__main__':
    passed = failed = 0
    # handles all testing of calculator functions
    # checks whether the expected answer was achieved. Adds one to the pass or fail tallies, also tells us what the fail was
    def check(name, got, expected):
        global passed, failed # global so the tallies outside the function can be updated
        if got == expected:
            passed += 1
        else:
            failed += 1
            print(f'FAIL {name}: got {got!r}, expected {expected!r}')
    
    # the expected error is raised -> pass, if not or no error then fail
    def check_raises(name, func, arg, error):
        global passed, failed
        try:
            result = func(arg)
        except error:
            passed += 1
        except Exception as exc:
            failed += 1
            print(f'FAIL {name}: raised {type(exc).__name__} ({exc}), expected {error.__name__}')
        else:
            failed += 1
            print(f'FAIL {name}: returned {result!r}, expected {error.__name__}')

    #conversions
    # check(name of test, actual result, expected result)
    check('to_roman 1', to_roman(1), 'I')
    check('to_roman 4', to_roman(4), 'IV')
    check('to_roman 1994', to_roman(1994), 'MCMXCIV')
    check('to_roman 3999', to_roman(3999), 'MMMCMXCIX')
    check('from_roman MCMXCIV', from_roman('MCMXCIV'), 1994)
    check('from_roman XLII', from_roman('XLII'), 42)

    #every number checked
    check('round trip 1..3999',
          all(from_roman(to_roman(n)) == n for n in range(1, 4000)), True)

    #checks range
    check_raises('to_roman 0', to_roman, 0, RomanError)
    check_raises('to_roman 4000', to_roman, 4000, RomanError)
    check_raises('to_roman -5', to_roman, -5, RomanError)

    #checks if actually a valid number
    for bad in ['', 'IIII', 'VV', 'IC', 'IL', 'XM', 'MCMC', 'IXI', 'MMMM', 'ABC']:
        check_raises(f'from_roman {bad!r}', from_roman, bad, RomanError)

    #checks form prompting
    try:
        from_roman('IIII')
    except RomanError as e:
        check('IIII message suggests IV', 'IV' in str(e), True)

    #checks tokeniser
    check('tokenise kinds', [t.kind for t in tokenise('X + V')],
          ['NUM', 'OP', 'NUM', 'END'])
    check('tokenise values', [t.value for t in tokenise('XIV-II')[::2]],
          [Fraction(14), Fraction(2)])
    check('tokenise brackets', [t.kind for t in tokenise('(I)')],
          ['LBRACKET', 'NUM', 'RBRACKET', 'END'])
    check('tokenise N', tokenise('N')[0].value, Fraction(0))
    check('tokenise GUI symbols', [t.text for t in tokenise('×÷−')[:3]],
          ['*', '/', '-'])
    check('tokenise blank', [t.kind for t in tokenise('   ')], ['END'])
    check_raises('tokenise bad char', tokenise, 'X & V', CalcSyntaxError)
    check_raises('tokenise lower case', tokenise, 'x', CalcSyntaxError)
    check_raises('tokenise bad numeral', tokenise, 'IIII+I', CalcSyntaxError)
    check('CalcSyntaxError is a CalcError', issubclass(CalcSyntaxError, CalcError), True)
    check('CalcMathError is a CalcError', issubclass(CalcMathError, CalcError), True)

    #standard operators
    check('add', calculate('X+V'), 'XV')
    check('subtract', calculate('X-V'), 'V')
    check('multiply', calculate('X*V'), 'L')
    check('divide', calculate('X/V'), 'II')
    check('single numeral', calculate('MMMCMXCIX'), 'MMMCMXCIX')
    check('spaces ignored', calculate('  X  +  V  '), 'XV')
    check('GUI symbols', calculate('X×V÷II−I'), 'XXIV')

    #checks pretence
    check('* before +', calculate('II+III*IV'), 'XIV')
    check('brackets first', calculate('(II+III)*IV'), 'XX')
    check('nested brackets', calculate('((II+III)*(IV-II))'), 'X')
    check('- is left to right', calculate('X-III-II'), 'V')
    check('/ is left to right', calculate('C/X/V'), 'II')

    #checks unary minus
    check('leading minus', calculate('-V+X'), 'V')
    check('double minus', calculate('--V'), 'V')
    check('minus after operator', calculate('X*-I*-I'), 'X')

    #Zero
    check('result zero', calculate('V-V'), 'N')
    check('N as input', calculate('N+V'), 'V')
    check('N times', calculate('N*MMM'), 'N')

    # Exact fractions in the middle are fine if the answer is whole
    check('exact fraction', calculate('X/III*III'), 'X')
    check('big middle step', calculate('MMM*II/II'), 'MMM')

    # Maths errors
    check_raises('divide by N', calculate, 'V/N', CalcMathError)
    check_raises('divide by zero bracket', calculate, 'V/(V-V)', CalcMathError)
    check_raises('negative result', calculate, 'V-X', CalcMathError)
    check_raises('too large', calculate, 'MMMCMXCIX+I', CalcMathError)
    check_raises('fraction result', calculate, 'X/III', CalcMathError)

    # Syntax errors
    check_raises('empty', calculate, '', CalcSyntaxError)
    check_raises('blank', calculate, '   ', CalcSyntaxError)
    check_raises('unclosed bracket', calculate, '(V+I', CalcSyntaxError)
    check_raises('extra closing bracket', calculate, 'V+I)', CalcSyntaxError)
    check_raises('ends too soon', calculate, 'V+', CalcSyntaxError)
    check_raises('two numerals', calculate, 'V (I)', CalcSyntaxError)
    check_raises('two numerals spaced', calculate, 'V I', CalcSyntaxError)
    check_raises('starts with *', calculate, '*V', CalcSyntaxError)
    check_raises('double operator', calculate, 'V*/I', CalcSyntaxError)
    check_raises('empty brackets', calculate, '()', CalcSyntaxError)

    # CalcState checks
    state = CalcState()
    check('can_press Q', state.can_press('Q'), False)
    check('can_press AC', state.can_press('AC'), True)
    check('can-press 7', state.can_press('7'), False)

    # Every bad input gives a CalcError (so the GUI never crashes)
    for bad in ['', 'V/N', 'IIII', 'V+', '(', 'X & V', 'V-X']:
        check_raises(f'CalcError for {bad!r}', calculate, bad, CalcError)

    print(f'\n{passed} passed, {failed} failed')


# GUI

# sets the size of the GUI and layout
COLUMN = 4
ROW = 4
LAYOUT = (
    ('AC', '(',')','÷'),
    ('M','D','C','×'),
    ('L','X','V','-'),
    ('I','⌫','+','='),
)

# general opening of window
window = tk.Tk()
window.title("Roman Numeral Calculator")
window.geometry('400x500')

# setting font and sizings
display_font = tkfont.Font(family='Helvetica', size=32)
result_font = tkfont.Font(family='Helvetica', size=32, weight='bold')
button_font = tkfont.Font(family='Helvetica', size=16)

# holds the expression, result and error
state = CalcState()
# set weight so the sizing is consistent
# row + 2 as the two above are the input and the output
for i in range(COLUMN):
    window.columnconfigure(i, weight=1)
for j in range(2,ROW+2):
    window.rowconfigure(j,weight=1)
window.rowconfigure(0,weight=1)
window.rowconfigure(1,weight=1)


# runs whenever a button is pressed: passes the key to CalcState, then
# updates both display lines (shows the error instead of the result if there is one)
def on_press(key):
    state.press(key)
    text.set(state.expression)
    if state.error is not None:
        result.set(state.error)
    else:
        result.set(state.result)

# takes the keyboard input and converts it into its button counterpart
def on_typing(event):
    if event.keysym == 'BackSpace':
        key = '⌫'
    elif event.keysym == 'Escape':
        key = 'AC'
    elif event.keysym == 'Return':
        key = '='
    else:
        key = event.char.upper() # makes sure always uppercase
    on_press(key) # calls on_press so no need for new logic 
    
# rescales all text when the window is resized
def on_resize(event):
    if event.widget is not window:   # Configure also fires for every button and label - only react to the window itself
        return
    base = min(event.width, event.height)
    display_font.configure(size=max(8, base // 12))
    result_font.configure(size=max(8, base // 12))
    button_font.configure(size=max(8, base // 18))

# lays out the screen making one button per key
# r+2 because rows 0 and 1 are the display lines; sticky='nsew' makes each button fill up its cell
# a=key saves the key when the button is made
# without it every button would use whatever key the loop finished on ('=') because the lambda only runs when clicked
for r, row in enumerate(LAYOUT):
    for col, key in enumerate(row):
        button= tk.Button(window, font=button_font, text=key,command=lambda a=key: on_press(a) )
        button.grid(row=r+2,column=col,sticky='nsew')



text = tk.StringVar() # hold the expression
text.set('')
result = tk.StringVar() # holds the result

# 0th row, the expression
display = tk.Label(window, textvariable=text, anchor='e',font=display_font)
display.grid(row=0,column=0,columnspan=COLUMN,sticky='nsew')

#1st row, the result or error 
display_result = tk.Label(window, textvariable=result, bg='grey', anchor='e',font=result_font )
display_result.grid(row=1,column=0,columnspan=COLUMN,sticky='nsew')

# sends every key typed on the keyboard to on_typing and resizes fonts
window.bind('<Key>', on_typing)
window.bind('<Configure>', on_resize)

# starts the calculator
window.mainloop()


# finding keyboard input
# kept for reference only 
'''# used to find the names of the different keyboard inputs independent of the main calculator code 
# this code was written to help with learning tkinter rather than just googling 
import tkinter as tk

def on_key(event):
    shown.set(f"char={event.char!r}  keysym={event.keysym}")

root = tk.Tk()
shown = tk.StringVar(value="press something")
tk.Label(root, textvariable=shown, font=("Courier", 16)).pack(padx=20, pady=20)

root.bind("<Key>", on_key)        # any key at all
root.bind("<Return>", lambda e: shown.set("ENTER pressed"))   # one specific key
root.mainloop()'''

