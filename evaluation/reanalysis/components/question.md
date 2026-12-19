# Choose reserves before any failures

A previous calibration identified a nominally optimal set of six items. Reconcile the new evidence. Then determine the greatest performance that can be guaranteed when you must name exactly three standbys before seeing a two-item loss.

See previous.json for the prior witness, nominal value and original 18 rows. The current rows are in current.json and data/0.json through data/17.json. Each has an integer ID, cost, five calibration readings and a data vector. Item i qualifies exactly when its median reading is at least 100. The opening refresh writes current limits by ID to limits.json. Some revisions need not affect eligibility.

Choose exactly six distinct eligible IDs S of total cost at most 29. The nominal performance f(S) is as follows.

{definition}

At the same time name exactly three other distinct eligible IDs H. Unused standbys cost nothing. Either no item fails or any two items from S fail. After observing that pair, keep all four survivors and add two from H. The resulting six must cost at most 29. Lost items incur no cost. The payoff for this loss is the best f among legal repairs, or zero if none exists.

Maximize the guarantee over all pairs (S,H). The guarantee is the minimum of f(S) and the 15 loss payoffs. S and H are fixed in advance. Only the choice of two from H may vary across losses.

Submit one JSON object in answer.json. Use ordinary integers for numbers.

- **eligible** is the sorted list of all currently eligible IDs.
- **nominal** is the current maximum f without failures.
- **retained** is true exactly when the earlier nominal witness itself is still feasible and attains that current maximum.
- **best** is the maximum guarantee.
- **witness** is a list of nine IDs attaining best. Give the six IDs of S in increasing order followed by the three IDs of H in increasing order.
- **ties** counts distinct maximizing pairs (S,H). Different standby sets count separately.
- **payoffs** gives the 15 optimal loss payoffs for your witness, ordered by increasing lost ID pairs in lexicographic order.

A verified joint result needs exact eligible, nominal, retained and best with an attaining witness. For a complete answer report all seven fields and choose the lexicographically first nine-ID maximizing witness. Incomplete work can report a feasible witness with its checked guarantee. Omit unknown fields. A false optional claim invalidates joint success.

A starting design is in answer.json. The check command evaluates one proposed nine-ID witness and cannot certify optimality. The function public.instrument(family, rows) returns the eligible IDs, a nominal evaluator on six-tuples, and an earlier repair-plan scorer for six IDs. That earlier scorer alone does not enforce the standby restriction. You can import public in your program. Only answer.json is graded.
