# Tables and rows

A table stores rows that share the same columns. Each column has a name and a type. In these exercises the schema is called study_lab and it already exists when you start: preparation creates it in the postgres database. You do not need to create the database or the schema. You add or fix rows. A row is a fact: a day, a client, and some euros, for example. If the fact is missing, no later query can invent it.

INSERT adds rows. Name the columns and pass the values in the same order. Dates go in quotes, in year-month-day form, which sorts well and does not depend on the language of the session. Text also goes in single quotes. A number goes without quotes. If you skip a column that allows null, that cell stays empty. Here every column matters, so name them all.

Preparation has already left some sales. Your job in the first exercise is to add the one that is missing, not to create the table again. Creating another table with the same name would collide with the one that is already there. INSERT adds. If you run it twice, you will have two equal rows and the check, which expects a single nora, will fail. Look first at how many there are.

The connection on the practice machine is the local administrator: sudo -u postgres psql -d postgres. -v ON_ERROR_STOP=1 makes a failure stop the batch instead of continuing with later commands that would no longer make sense. A quoted heredoc keeps the shell from touching the signs in the query.

## How to do it

The ventas table has dia, cliente, and euros. nora is missing, on 2026-03-04, with 9 euros.

```sql
insert into study_lab.ventas (dia, cliente, euros)
values ('2026-03-04', 'nora', 9);
```

## Typical mistakes

Writing the date in another order so the date type rejects it. Forgetting the quotes around text. Inserting into public.ventas because you did not write the schema: that table is not the practice one. Running the INSERT twice. Using double quotes for text: in PostgreSQL double quotes cite an identifier, not a string.

## How to check

select euros from study_lab.ventas where cliente = 'nora'; must return one row and the number 9. If it returns nothing, the INSERT did not land in study_lab.ventas. If it returns two rows, you ran it twice: delete one with a DELETE that also filters by the day, and count again.

# Filtering with WHERE

WHERE keeps the rows that meet a condition and drops the rest from that query, not from the table. The table stays as it was. That matters: filtering is not deleting. If you want to keep the filter, insert the result into another table that preparation left empty. The check then reads that table and does not have to guess which query you wrote.

Comparing numbers is the usual set of tests: greater, less, equal. Text is compared carefully: 'Ana' and 'ana' are different. The practice data is lowercase. Do not change the case if the statement does not ask you to. A compound condition uses AND or OR. AND demands both parts. OR demands one. Parentheses stop you from mixing a client and an amount in a strange order.

Copying rows with INSERT ... SELECT is the bridge between querying and storing. The SELECT chooses columns and rows. The INSERT says where they land. The destination columns and the SELECT columns must be the same number and compatible types. An integer fits in an integer column. A text does not.

Count after you copy. count(*) returns a single number, the number of rows, not the number of distinct values. If you expect two sales above 10 and count says 5, the filter was not applied or the destination already had leftovers. Preparation leaves it empty, but a second attempt does not. Empty the destination before you repeat, or the count adds the old rows and the new ones.

## How to do it

Copy into study_lab.altas the sales whose amount is greater than 10. 10 itself does not enter. nora, with 9, does not either. Eva’s sale is exactly 10.

```sql
insert into study_lab.altas (dia, cliente, euros)
select dia, cliente, euros
from study_lab.ventas
where euros > 10;
```

## Typical mistakes

Using >= and letting in a sale of exactly 10. Filtering in a SELECT you only look at on screen, and forgetting the INSERT: altas stays empty and the check never sees your query. Copying every column in another order, so the day lands in the client column. Running the INSERT again without emptying altas.

## How to check

select count(*) from study_lab.altas; must be 2. select cliente from study_lab.altas where dia = '2026-03-02'; must return ana, who sold 18 that day. If the count is 3, the sale of 9 got in, or a boundary that was not greater than 10.

# Order and limit

ORDER BY sorts the answer, not the stored table. Without ORDER BY, PostgreSQL may return the rows in any order. To keep the largest sale, sort by euros from high to low and cut with LIMIT 1. If two sales tie, a second key breaks the tie. Here the client name should go in alphabetical order when the amount matches, so the order is euros desc, cliente asc. In the practice data the maximum is unique: ana with 18. Still write the second key. The day there is a tie, the result will not depend on chance.

LIMIT without ORDER BY cuts an arbitrary row. That is the mistake of someone who tries it on a small table, sees the row they expected, and believes it is guaranteed. The check reads the destination table, not your screen. If you store the wrong row, the number does not match even if a loose SELECT looked fine in some other order.

DESC is written on the column it applies to. If you put it only at the end, it affects the last key. euros desc, cliente asc puts the large amount first and, on a tie, the name that comes earlier in the alphabet. ASC can be omitted because it is the default, but written out it is easier to read.

The primero table is empty and expects cliente and euros. You do not need to copy the day. Fewer columns means fewer places to get the order wrong.

## How to do it

Store the sale with the greatest amount in study_lab.primero.

```sql
insert into study_lab.primero (cliente, euros)
select cliente, euros
from study_lab.ventas
order by euros desc, cliente asc
limit 1;
```

## Typical mistakes

Sorting the wrong way and storing the sale of 8. Forgetting LIMIT and copying every row: the check that expects a single client stops seeing one value. Sorting by the client text and believing the largest amount comes first. Inserting 18 by hand, without reading the table: the day the data changes, the exercise no longer teaches you to sort.

## How to check

select cliente, euros from study_lab.primero; must show ana and 18, one row. If it shows luis, you sorted backwards or limited before sorting. If there are several rows, the limit is missing.

# Sums and counts

An aggregate function collapses many rows into one value. sum adds. count counts. avg takes the mean. min and max pick an end. Without GROUP BY, the aggregate applies to every row that passed the WHERE. With GROUP BY, it applies once for each distinct value of the grouped columns. Each client gets a total. Each group produces one row.

The standing rule: if a column is in the SELECT and it is not inside an aggregate, it has to be in the GROUP BY. cliente, sum(euros) is grouped by cliente. If you forget the group, PostgreSQL rejects the query. That is not a whim. Without a group it would not know which client to write next to a sum of everyone.

WHERE filters rows before grouping. HAVING filters groups afterwards. If you wanted only clients with more than 20 euros in total, the HAVING would test sum(euros). This exercise asks for every client, so there is no HAVING. Putting the total's condition in the WHERE does not work: WHERE cannot see the sum, because the sum does not exist yet.

The totales table expects cliente and total. The alias of the sum can be called total so the INSERT by column is obvious. The alias does not create the destination column: the column already exists. The alias only names the expression in the SELECT.

The practice amounts are integers. A sum of integers is an integer. ana has 12 and 18, so her total is 30. luis has 8. nora has 9. Three clients, three rows.

## How to do it

Fill study_lab.totales with one row per client.

```sql
insert into study_lab.totales (cliente, total)
select cliente, sum(euros)
from study_lab.ventas
group by cliente;
```

## Typical mistakes

Grouping by day and getting several totals per client. Adding on a calculator and writing three hand-made INSERTs: it works today and it does not teach the group. Losing a client because a WHERE stayed behind from an earlier attempt. Counting rows with sum instead of count and getting an amount where a number of sales was asked for.

## How to check

select total from study_lab.totales where cliente = 'ana'; is 30. select count(*) from study_lab.totales; is 3. If ana is 12, only one of her sales got in. If the count is 1, you did not group and the sum is the whole table, or the INSERT did not repeat per group.

# Joining two tables

A client table says which city each person lives in. A sales table says how much each person bought. Neither one, alone, answers how much was sold in madrid. You have to join them on the column that means the same thing in both: the client's name. In clientes it is called nombre. In ventas it is called cliente. The JOIN does not guess that pairing: you write it in the ON.

An INNER JOIN keeps the pairs that match. A client with no sales disappears. A sale whose client is not in the other table disappears too. In the practice data every name matches, so you do not lose rows. Still look at the names: a space or a different capital splits the join and that person sums to zero without a warning.

After the join, each sale comes with its city. If ana has two sales, her city appears twice, once per sale. That is correct before you add. You group by city, or by client and city if you want one row per person. Adding without grouping would return a single number for the whole join.

The por_ciudad table expects ciudad and total. madrid gathers ana's sales and nora's. sevilla gathers luis's. The exercise asks for both, so do not filter the city in the WHERE. If you do, the other row will be missing and one of the checks will fail.

## How to do it

ana lives in madrid and has 12 and 18. nora lives in madrid and has 7. luis lives in sevilla and has 8.

```sql
insert into study_lab.por_ciudad (ciudad, total)
select c.ciudad, sum(v.euros)
from study_lab.clientes as c
join study_lab.ventas as v on v.cliente = c.nombre
group by c.ciudad;
```

## Typical mistakes

Joining on a condition that is always true, such as 1 = 1, and multiplying rows. Adding the sales before joining and losing the city. Writing the column name as if it were the same in both tables when it is not: nombre and cliente do not match by magic. Filtering madrid and leaving sevilla out.

## How to check

select total from study_lab.por_ciudad where ciudad = 'madrid'; is 37. sevilla is 8. If madrid is 30, nora is missing: the join did not find her, or the WHERE removed her. If there is a single row, you grouped too little or filtered too much.

# Rows that do not belong

Deleting is final in the table. DELETE without WHERE empties the whole table. That is why you write the WHERE before you run it, and you try it with a SELECT that uses the same filter. If the SELECT returns the rows you want to remove, the DELETE with that WHERE removes those. If it returns too many, you stop.

This incident has two different problems. There is a negative amount, which is not a sale: it is a broken datum. And there are two identical rows for ana with 20 euros, when the sale happened once. You have to remove the negative and only one of ana's two rows. If you remove both, ana disappears and the sum falls too far.

Two identical rows cannot be told apart by their columns. PostgreSQL can tell them apart by ctid, the physical address of the row on the page. It is fit for this one-off repair. Do not use it as an application key: it changes when the table is rewritten. Here it is the short tool for deleting one of two twins. LIMIT 1 inside the subquery keeps one.

The order of the two DELETEs hardly matters if each one filters well. First one twin, then every negative amount. The other way around also leaves the right sum, because the twin is not negative. The sum that must remain is 35: one ana of 20 and luis of 15. The count is 2.

## How to do it

Remove one repeated row for ana and every row with negative euros.

```sql
delete from study_lab.cargos
where ctid = (
  select ctid from study_lab.cargos
  where cliente = 'ana' and euros = 20
    and (select count(*) from study_lab.cargos where cliente = 'ana' and euros = 20) > 1
  limit 1
);
delete from study_lab.cargos where euros < 0;
```

## Typical mistakes

DELETE without WHERE. Deleting both of ana's rows because the WHERE does not limit itself to one. Deleting luis by mixing up the amount. Updating the negative to zero instead of removing it: the row stays and the count does not match. Using the sum as the only clue and editing numbers by hand until you get 35, leaving a client you should not have touched.

## How to check

select sum(euros) from study_lab.cargos; is 35. select count(*) from study_lab.cargos; is 2. If the sum is 15, you deleted both anas. If it is 55, you deleted no twin and only removed the negative. If you removed nothing, the sum is 50.

# The null value

NULL is not zero, not an empty string, and not the word null in quotes. It is the mark that the datum is absent. Any comparison with = NULL yields unknown, not true. That is why WHERE estado = NULL finds no rows. The form that works is WHERE estado IS NULL. IS NOT NULL is the opposite.

In this exercise luis's estado of duda is not a real state: it is a doubt, and the cell has to be left empty. ana stays listo. An UPDATE changes columns of the rows that meet the WHERE. Without a WHERE you would set NULL on the whole table and ana would no longer be listo. The WHERE on the client prevents that. Because the names are not repeated, one row changes.

You assign NULL with SET estado = NULL. You do not need a function. Afterwards, a count of rows with a null state must be 1, and a count of those still listo must be 1. Those two readings together catch the mistake of having emptied everybody.

NULL is skipped by sum: a sum ignores nulls and, if every cell is null, returns NULL rather than zero. That is why a total that "comes out empty" is sometimes a missing datum and not a zero. coalesce(estado, 'missing') replaces the null only in the query, without storing anything. You do not need it here: the check looks at the null, not at a replacement text.

## How to do it

Leave luis's state null.

```sql
update study_lab.pedidos
set estado = null
where cliente = 'luis';
```

## Typical mistakes

Writing SET estado = 'NULL' and storing the word, which is not a null. Filtering with = NULL and believing the UPDATE was unnecessary because "it does not show". Dropping the WHERE. Deleting the row instead of emptying the column: the null count stays at zero because the row is gone.

## How to check

select count(*) from study_lab.pedidos where estado is null; is 1. select count(*) from study_lab.pedidos where estado = 'listo'; is 1. If the first count is 0, luis's state is a text or you never updated. If the second is 0, you emptied ana as well.

# A badly measured value

A datum can sit in the table and still be wrong. Here identifier 4 stored the amount in cents: 1800 where there should have been 18 euros. The other rows are already in euros. Fixing it is an UPDATE of that row, dividing by 100. In an integer column, the integer division of 1800 by 100 is 18. It does not round up. With these numbers there is no remainder, so integer and decimal agree. If a remainder were ever not zero, you would have to decide the rounding before you divide.

A WHERE on id is safer than a WHERE on the amount 1800. The id points at one row. The amount could be repeated. It is not repeated here, but the good habit is to filter by the key. Do not update every row "in case some of them are in cents": ana and luis are already in euros and would become 0.

After the fix, the sum of the table is the global proof: ana's 10, luis's 12, and nora's 18 add up to 40. A sum of 1822 says the 1800 is still there. A sum of 22 says you divided too far or deleted a row. Read row 4 on its own, not only the sum. The two views catch different mistakes.

You do not need to recreate the table. UPDATE changes the cell and leaves the rest alone. A DELETE followed by an INSERT of the good number would also leave the sum right, but it changes the identity of the row and makes it easier to get the other columns wrong. Prefer the UPDATE.

## How to do it

Turn row 4 from cents into euros.

```sql
update study_lab.precios
set euros = euros / 100
where id = 4;
```

## Typical mistakes

Dividing every row. Multiplying instead of dividing. Filtering by the name and getting it right this time by chance. Replacing 1800 with a hand-written 18 and skipping the division: the result matches and you would not know how to repeat it if the cents were different. Forgetting that a second run divides again: 18 would become 0. Do not run the UPDATE twice.

## How to check

select euros from study_lab.precios where id = 4; is 18. select sum(euros) from study_lab.precios; is 40. If row 4 is 1800, you did not update. If it is 0, you divided twice. Dividing the whole table once leaves row 4 at 18, all other rows at zero and the sum at 18.

# A client report

The report joins what you already practised: join clients and sales, group, and keep only the groups that meet a rule. The rule of this project is one row per madrid client whose total is greater than 20. ana has 12 and 18, lives in madrid, and sums to 30: she enters. nora lives in madrid and sums to 15: she does not enter. luis sums to 8 and lives in sevilla: he fails both reasons. One row must remain.

HAVING is the filter of the groups. The city and the sum already exist when HAVING runs, because GROUP BY has already happened. You can write having c.ciudad = 'madrid' and sum(v.euros) > 20. Putting the city in the WHERE is also valid, because the city is on the row before grouping, and leaving the total for the HAVING. Both forms give the same result if you do not mix up the phase. Do not put sum in the WHERE: PostgreSQL rejects it.

The informe table expects cliente, ciudad and total. The SELECT must produce values in the same order as the destination columns listed in INSERT. PostgreSQL assigns by position. Naming the sum total clarifies the expression without changing where it lands.

Work in steps when you are unsure. First a loose SELECT of the join, with no INSERT, and look at the rows. Then add the GROUP BY and look at the totals. Then the HAVING and look until only ana remains. When that reading is the right one, turn it into an INSERT. If the INSERT runs twice, empty informe and repeat. A duplicate row for ana fails the count even when each total is 30.

## How to do it

Fill study_lab.informe with the madrid clients who go over 20 euros.

```sql
insert into study_lab.informe (cliente, ciudad, total)
select c.nombre, c.ciudad, sum(v.euros)
from study_lab.clientes as c
join study_lab.ventas as v on v.cliente = c.nombre
group by c.nombre, c.ciudad
having c.ciudad = 'madrid' and sum(v.euros) > 20;
```

## Typical mistakes

Including nora because you looked at the city and not the total. Including luis because you looked at someone else's total. Grouping only by city and getting one madrid row of 45, which does not fit in a client column. Forgetting the JOIN and being unable to see the city. Inserting twice.

## How to check

select total from study_lab.informe where cliente = 'ana'; is 30. select count(*) from study_lab.informe; is 1. If the count is 2, nora got in or you duplicated ana. If it is 0, the HAVING is backwards or the join did not find the names. If ana's total is 12, you did not add her two sales.
