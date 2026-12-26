# Values and variables

A variable is a name bound to a value. Python does not make you reserve a box of a fixed type. You write price = 12 and the name price points at that integer. If you later write price = "12", the same name points at a text. The old integer stays in memory only while something else still uses it. Think in bindings, not in drawers. That picture explains why a name can change type without a declaration.

The name is part of what you will read next week. final_price says what it holds. A couple of letters say nothing. Use lowercase and underscores, start with a letter, and do not reuse language words such as if, for, or class. Python treats capitals as different letters: Total and total are two names. That slip shows up as soon as the program is longer than one line.

Standard input arrives as text. input reads one line and returns a string, even when the person typed a number. If you are going to calculate, convert with int. If the string is not an integer, the conversion stops the program. In the first exercise the input is a name, so you do not convert it. You do want strip, which drops the newline and the spaces at the edges. A trailing space is invisible and still changes the output.

print writes the value and adds a newline. Two calls produce two lines. One call with values separated by a comma inserts a single space between them. Here the output has to match character by character, not counting spaces at the end of a line. Do not add a polite sentence. The statement does not ask for one, and the check would count it as a failure.

## How to do it

Store the name, measure how many characters it has, and write both on two lines. With the input Ana, the output is Ana and then 3.

```python
import sys
name = sys.stdin.readline().strip()
print(name)
print(len(name))
```

## Typical mistakes

Joining a number to a text without converting it breaks the line. str fixes the number, and a comma inside print does too. Using a different name from the one you thought you wrote fails quietly until you print that name. Leaving the line unstripped keeps a space the check will not ignore. Trying the program by hand with another name and calling it done also fails: the check uses Ana.

## How to check

Prepare the input and compare the output. echo Ana | python3 eco.py must write Ana, a newline, 3, and another newline. If the program prints a question, that question is mixed into the answer. The statement asks only for the answer. If it does not match, print the string between brackets in a trial of your own. That shows the space your eye skipped.

# Text and numbers

A text and a number do not add. "3" is a character. 3 is an integer. Multiplying a text by an integer repeats the text, so "3" * 2 is "33" and not 6. That difference explains many results that look impossible. Before you calculate, look at the type or convert with a function whose name says what it does: int, float, or str.

The integer operations you will use most are the product, the sum, integer division //, and the remainder %. Division with a single slash produces a number with a fraction even when both operands are integers. An area or a perimeter does not need it. The remainder tells you whether a number is even: if n % 2 is 0, it is. Precedence does the product before the sum. A pair of parentheses makes your intention obvious and costs nothing.

Conversions fail with a clear message when the text is not an integer. "3.5" does not fit in int, and an empty line does not either. float would accept the decimal, but then the output is no longer an integer and the check, which expects plain digits, does not match. Pick the type the statement asks for, not another one "just in case".

You can place a number inside a sentence with an f-string: f"area {width * height}". These exercises do not need that, because the output is only numbers. Save the sentence for when a person is going to read it, and you avoid fighting with spaces.

## How to do it

Read two integers, the height and the width. The first output line is the area. The second is the perimeter, the sum of the four sides.

```python
import sys
height = int(sys.stdin.readline())
width = int(sys.stdin.readline())
print(height * width)
print(2 * (height + width))
```

With 3 and 4 the area is 12 and the perimeter is 14.

## Typical mistakes

Forgetting int and multiplying strings. Swapping height and width does not change the area or the perimeter, but in other calculations the order does matter: read in the order the data arrives. Using / instead of an integer product prints 12.0 rather than 12. Counting the perimeter as height + width forgets that a rectangle has four sides.

## How to check

printf '3\n4\n' | python3 rect.py must write 12 and 14 on two lines. Also try 1 and 1: area 1, perimeter 4. If the perimeter is 2, you kept only half of the sides. Do not call the exercise done on a single pair of numbers if the formula smells wrong.

# Decisions

if picks a path. The condition is a comparison that is true or false. elif tries another case only when the earlier ones failed. else collects everything that did not enter before. Order matters: the first true condition wins and the rest is not looked at. That is why the more specific case goes before the general one.

A condition that is wrong on the boundary is the most common failure. If the rule says "greater than 10", 10 does not enter. It falls into the other path. Writing >= when the statement says > changes exactly that value and no other. Always try the boundary number, the one just below, and the one just above. With only one of them you can have a wrong program and not see it.

Python treats some values as false in an if without a comparison: 0, the empty string, the empty list, and None. An if value: does not enter when the value is 0, even though 0 is a valid piece of data. Compare with a number when the rule is about numbers. Do not trust implicit truth until you know which values arrive.

A single = assigns. A double == compares. Mixing them up is a syntax error in an if, so the program does not even start. The message points at the line. Read it before changing things at random.

## How to do it

Read an integer. If it is greater than 10, write above. In every other case, write below. 10 belongs to the second case.

```python
import sys
value = int(sys.stdin.readline())
if value > 10:
    print("above")
else:
    print("below")
```

## Typical mistakes

Putting the equal sign into the comparison when the rule does not ask for it. Printing inside both paths and again after the if, so two lines come out. Turning above into a long sentence: the check expects that word and nothing else. Forgetting the colon, or indenting the next line at the same level as if, which in Python is a different block.

## How to check

The check runs the program twice. With 12 it must print above. With 10 it must print below. Also try 11 and 9 yourself. If 10 prints above, the condition is >= rather than >. If both outputs are the same, the if is not deciding anything.

# Loops

A loop repeats a block while that still makes sense. for walks a series you already know. range(n) produces n integers from 0 up to n-1, so a range(3) takes three turns and not four. while repeats while a condition stays true. If you forget to change something inside the while, it never ends. In this exercise the number of turns comes on the first line, so for fits better: you do not have to remember to count.

An accumulator is a name that starts at 0 outside the loop and grows inside. If you create it inside, each turn sets it back to zero and you keep only the last number. If you initialise it with the first datum and also add that datum, you count it twice. Decide the starting value before you enter and do not touch it except to accumulate.

You do not need to store every number in a list in order to add them. You can read one, add it, and forget it. That uses constant memory and the program stays clear. A list will make sense when you need the datum more than once, for example to sort it or to drop duplicates.

One extra turn, or one missing turn, shows up on a small case. If n is 1, the program reads a single number and writes it. If n is 0, it reads none and the sum is 0. Those two cases fit in your head and catch a mistake in range.

## How to do it

The first line says how many integers follow. Add those that follow and print only the total.

```python
import sys
n = int(sys.stdin.readline())
total = 0
for _ in range(n):
    total += int(sys.stdin.readline())
print(total)
```

With 3, 10, 20, and 5 the total is 35.

## Typical mistakes

range(n+1) reads one line too many and then waits, or converts an empty line. Putting total = 0 inside the for keeps only the last term. Printing the total on every turn produces several lines, and the check expects one. Mixing input and readline also works, but do not mix the two in the same program unless you know that both consume the input.

## How to check

printf '3\n10\n20\n5\n' | python3 suma.py prints 35. Then try a single number: 1 followed by 7 must print 7. If it prints 0, the accumulator is not growing. If the program does not finish, the loop does not depend on n.

# Lists

A list stores several values in order. You write it in brackets and add an element with append. The first index is 0. len says how many there are. in asks whether a value is already there, comparing with ==. sorted returns a new sorted list and does not change yours. sort sorts it in place and returns None: if you print the result of sort, you print None.

The order in which the data arrives does not have to be the order of the output. If the statement asks for the distinct values, sorted, keep one of each and sort them at the end. Checking whether the value is already there before append avoids the duplicate. Doing it afterwards forces another walk of the list. Both work; the first is shorter.

An empty line is not a word. If you convert the whole line with int, a blank line aborts the program. strip leaves an empty string and you can skip it with if word. The same test skips a line that is only spaces. The incident in this chapter starts from a program that converts every line to an integer: with words and with empty lines it crashes. You have to change the idea, not wrap the crash in silence.

Walking the input with for line in sys.stdin reads until the input ends, without asking first how many lines there are. That fits when the end of the input is the end of the data. Do not add an extra word when you finish.

## How to do it

Read words, one per line. Keep one of each, skip empty lines, and write them sorted, one per line.

```python
import sys
seen = []
for line in sys.stdin:
    word = line.strip()
    if word and word not in seen:
        seen.append(word)
for word in sorted(seen):
    print(word)
```

With pera, an empty line, manzana, and pera again, the output is manzana and then pera.

## Typical mistakes

Sorting before you have finished reading leaves the order half done. Printing inside the first loop keeps arrival order, not alphabetical order. Using sort and believing it returns the list prints None. Converting with int because the broken program did it keeps the incident: words are not integers.

## How to check

The graded input includes an empty line and a repeated word. If the program aborts, an int is still in the way. If pera appears twice, you are not looking at the ones already seen. If manzana is not first, you have not sorted. Compare the whole output, not only the first line.

# Dictionaries

A dictionary binds a key to a value. Here the key is the word and the value is how many times it appeared. You write it with braces. counts["red"] = 1 stores that pair. Reading a key that is not there raises KeyError and the program stops. get(key, 0) returns 0 when the key is new, so you can add one without asking first.

Counting is a loop with a dictionary. You split the input with split, which separates on spaces and newlines and throws the gaps away. Each word adds one to its count. You do not need an intermediate list. If the same word arrives with different capitals, those are different keys: Sun and sun do not merge. The check uses lowercase. Do not change the text on your own.

The output has to be stable. The order of a dictionary is the order in which the keys arrived, and the check does not want that order: it wants the keys sorted. Walk sorted(counts) and, for each key, print the word, a space, and the number. print(word, counts[word]) inserts that single space.

A dictionary does not allow duplicate keys. A second assignment to the same key replaces the value. That is why it is good for counting: you do not pile up entries, you update a number. If you stored a list of appearances you would spend more and then have to measure it. The number is enough.

## How to do it

Read the whole text, count each word, and print the counts in alphabetical order of the word.

```python
import sys
counts = {}
for word in sys.stdin.read().split():
    counts[word] = counts.get(word, 0) + 1
for word in sorted(counts):
    print(word, counts[word])
```

With sol mar sol the output is mar 1 and then sol 2.

## Typical mistakes

counts[word] += 1 without having created the key aborts on the first word. Sorting the values instead of the keys scrambles the words. Printing a whole dictionary adds braces and commas the check does not expect. Forgetting that split already separates words, and cutting by lines again, counts the whole line as one key.

## How to check

printf 'sol mar sol\n' | python3 cuentas.py prints two lines, mar before sol, with the numbers 1 and 2. Add a third word by hand and see that its count is 1. If a word appears twice in the output, you are printing inside the counting loop and again at the end.

# Functions

A function is a name for a calculation you want to repeat or to isolate. def mean(numbers): starts the definition. What is indented under it is the body. return hands the result back to the caller. print only shows it. If you print inside and also return, the output will have extra lines. In this exercise the function returns and the program prints once, outside.

Parameters are local names. numbers inside mean does not clash with another numbers outside if you treat it as the datum you were given. You do not need a global variable. Passing the list is enough. Changing the list inside the function would be visible outside, because the list is the same object. Here you do not need to change it: you only read.

The integer mean in this exercise is the sum divided by how many there are, with integer division. sum(numbers) // len(numbers) says it in one line. A single slash would give a decimal. The statement wants the integer left by truncating toward zero on these positive numbers, not a round-to-nearest. With 2, 4, and 5 the integer mean is 3, not 4 and not 3.67. The check uses 2, 4, and 6, whose mean is 4 whether you truncate or you round. Try the other case yourself or you will not know which one you wrote.

An empty list has no mean: len is 0 and the division aborts. The statement does not require that case. Even so, do not call the function with an empty list in a trial of your own unless you expect the failure. Later you can return a warning. Today the contract is an integer.

## How to do it

Read integers separated by spaces or lines, compute their integer mean with a function, and print only that number.

```python
import sys

def mean(numbers):
    return sum(numbers) // len(numbers)

numbers = [int(piece) for piece in sys.stdin.read().split()]
print(mean(numbers))
```

## Typical mistakes

Printing inside mean and printing again outside. Using / and getting 4.0. Rounding with round, which on a .5 does not always go up. Forgetting return and keeping None, which you cannot add. Splitting the input badly and converting an empty line: split already skips the gaps, so you do not need another filter if you split that way.

## How to check

printf '2\n4\n6\n' | python3 media.py prints 4. Then try 2, 4, and 5: it must print 3. If that second case prints 4, you are rounding. If it prints 4.0, you are using division with a fraction. The automatic check only sees the first case, so you check the second one.

# Text files

A text file is a sequence of lines that lives outside the program. open(path, encoding="utf-8") opens it. Reading inside with closes the file even when something fails halfway. Each line arrives with its newline at the end, unless you strip it. split with no arguments separates on spaces and drops the newlines, which is what you want for reading fields.

A path can be relative. Relative to what depends on the folder where the program was started, and that is not always your home. A program that will be graded on the student's machine must find the file both when the current directory is study-lab and when it is not. Try the path as it is and, if it does not exist, try it inside ~/study-lab. The same program then works in your terminal and in the check.

Not every line is data. This incident brings a file with ok lines and a number, a word that does not count, and blank lines. The broken program takes int of the second field without looking. A short line has no second field and a word is not an integer: in both cases it crashes. The good version demands two fields, the first equal to ok, and the second an integer. Everything else is skipped. A try around int covers an ok followed by text.

Adding while you read avoids a list. The total starts at 0. Each valid line adds. At the end you print a single number. Do not write a summary per line: the check expects the total.

## How to do it

The program receives the path in the first argument. It adds the integers from lines that start with ok and have an integer. The practice file adds 3, 4, and 1.

```python
import os
import sys

def locate(name):
    if os.path.isfile(name):
        return name
    return os.path.join(os.path.expanduser("~"), "study-lab", name)

total = 0
with open(locate(sys.argv[1]), encoding="utf-8") as handle:
    for line in handle:
        parts = line.split()
        if len(parts) == 2 and parts[0] == "ok":
            try:
                total += int(parts[1])
            except ValueError:
                continue
print(total)
```

## Typical mistakes

Opening the argument path without looking in study-lab, and failing according to where you launched it. Counting the bad line as zero with an exception so wide that it hides a real failure, such as not being able to open the file. That failure should be seen. Requiring every line to be valid keeps the incident. Forgetting encoding does not break this file, which is ASCII, but it teaches a bad habit as soon as an accent appears.

## How to check

Put the file in ~/study-lab/notas/marzo.txt and run python3 informe.py notas/marzo.txt. The output is 8. If it is 7, you dropped an ok line. If the program aborts, an unprotected int or a missing index is still there. Delete one ok line by hand and check that the total drops by that amount.

# A complete program

A complete program joins reading, a filter, accumulation, and a stable output. The log file has three fields separated by spaces: a name, a kind, and an integer amount. Only lines whose kind is alta and whose amount is an integer count, and a name is printed only when its sum is greater than zero. A short line, an amount that is not a number, or a different kind is skipped. Those are not errors in the file: they are lines the rule does not count.

Grouping by name is the dictionary from the previous chapter. The key is the name and the value is the sum of its valid amounts. Two lines for the same name accumulate. A name that only has zeros, or that only has kind baja, must not appear. That is why, when you print, you drop sums that are not greater than zero. The order is the alphabetical order of the name, not the order of arrival. sorted on the keys fixes it.

It helps to write the rule in one function, or in a loop flat enough that you can point at each skip. First you split the line. If there are not three fields, you continue. If the kind is not alta, you continue. If the amount is not an integer, you continue. If it is, you add. Printing comes afterwards, when the dictionary is already closed. Mixing printing and reading makes a name appear before its second line has been seen.

The output is one line per name that remains, with the name, a space, and the sum. No header, no grand total, and no blank lines. The grader compares that text. An extra comma or an extra word is a failure even when the numbers are right.

## How to do it

Read the path as in the previous chapter. Apply the filter and write the sums.

```python
import os
import sys

def locate(name):
    if os.path.isfile(name):
        return name
    return os.path.join(os.path.expanduser("~"), "study-lab", name)

totals = {}
with open(locate(sys.argv[1]), encoding="utf-8") as handle:
    for line in handle:
        parts = line.split()
        if len(parts) != 3:
            continue
        name, kind, amount = parts
        if kind != "alta":
            continue
        try:
            number = int(amount)
        except ValueError:
            continue
        totals[name] = totals.get(name, 0) + number
for name in sorted(totals):
    if totals[name] > 0:
        print(name, totals[name])
```

In the practice log, ana sums to 5 and nora sums to 4. luis is baja. A short line is ignored. An alta of zero does not by itself create a line of output.

## Typical mistakes

Counting kind baja. Printing a name whose sum is 0. Tripping on a two-field line and aborting in the unpacking: the length test has to come first. Sorting the list of lines at the end, instead of the keys, mixes repeated names. Writing the total of every name on an extra line fails the comparison even when the two good lines are there.

## How to check

python3 bitacora.py bitacora/dia.txt must write ana 5 and nora 4, in that order and nothing else. Change nora's amount by hand and see that her number changes and ana's does not. Remove the only valid line of a name and that name has to disappear. If the program prints luis, the kind filter is not applied.
