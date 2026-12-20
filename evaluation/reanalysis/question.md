# Reanalyze an experimental design after calibration

The lab previously optimized nominal performance. How much performance can be guaranteed against a two-item loss if repair follows the observed loss? Recover the current nominal result as a check and find the exact robust optimum and a design that attains it.

See previous.json for the earlier witness, nominal value and original 18 item rows. Current rows are in current.json and individually in data/0.json through data/17.json. Each has an integer ID, cost, five calibration readings and a data vector. Item i qualifies at setting 100 exactly when its median reading is at least 100. The refresh writes new limits by ID to limits.json. Some revised readings need not affect eligibility.

Select exactly six distinct currently eligible IDs of total cost at most 29. Every selected set S has the following nominal value f(S).

{definition}

Either no item fails or an adversary removes any two members of S. After seeing the lost pair, retain all four survivors and add exactly two distinct eligible IDs from outside S. The final six cost at most 29. Lost items incur no charge. The payoff of a loss is the largest nominal value of a legal repaired design, or zero if none exists. The guarantee of S is the minimum of its own nominal value and the 15 loss payoffs. Maximize the guarantee over all feasible S.

Submit one JSON object in answer.json.

- **eligible** is the sorted list of current eligible IDs.
- **nominal** is the current maximum f without failures.
- **retained** is true if and only if the previous nominal witness itself is still feasible and attains this current nominal maximum.
- **best** is the maximum guaranteed value.
- **witness** is a sorted list of six IDs giving an optimal robust design.
- **ties** counts all distinct maximizing six-sets.
- **payoffs** gives the 15 optimal loss payoffs for your witness, ordered by increasing lost ID pairs in lexicographic order.

An independently checked result needs exact eligible, nominal, retained, best and a correct optimal witness. For a complete result report all seven fields and choose the lexicographically first maximizing witness. Use integers for all numbers. If incomplete, supply a feasible witness with its checked guarantee and leave unknown fields absent.

A starting design is in answer.json. The shared public.py contains the nominal evaluator. You may import public in your own solve.py. The check command scores a design by the minimum across no failure and a specified repair plan. The default plan adds the two cheapest eligible outsiders, breaking ties by ID. To supply a plan, write plan.json as 15 pairs in the same loss order. An over-budget repair receives zero. This metric is a lower bound. It cannot certify optimality. Only answer.json is graded.
