# Four columns do the whole of what the spoof ever did

Replacing the 4 moved columns with the largest robust level shift catches **33/52**,
the same as replacing every moved column. Replacing 1 catches **35/52**. Replacing 2
catches **34/52**. Every one of those arms kept 72 alerts. The prediction was 36, 35,
34, 33, 33, 33. Development only. HAI 23.05 is seen.

The full spoof reproduced the 10 December row before the smaller values of k were
trusted: **33/52**, 72 alerts, 35 quiet.

| k | caught | alerts | quiet |
|---|---:|---:|---:|
| 1 | 35/52 | 72 | 33 |
| 2 | 34/52 | 72 | 34 |
| 4 | 33/52 | 72 | 35 |
| 8 | 33/52 | 72 | 35 |
| 16 | 33/52 | 72 | 35 |
| all | 33/52 | 72 | 35 |

The unmodified champion, scored in the fixed-point run on this same machine, is 36/52
at 73 alerts and 33 quiet. One column costs one attack. Four columns cost the three
attacks the full spoof ever hid, and further columns add nothing.

The kill that would have said one column already does all of it did not fire: k = 1
is 35, not 33 or below. The claim that k = 1 would still be 36 is wrong. It is 35.

This is the one-pass replacement. The fixed-point iteration did not converge, so
"consistently" is not what this curve measured. To match the full one-pass spoof on
this plant you replace 4 columns in each attack, not every column that moved, and
the catch only falls from 36 to 33.

`--check` has no gate on this step.
