# V9 paired analysis

Independent recalculation matched all 168 normalized and raw page scores. Eight records worsened in normalized CER or WER and another twelve worsened only on raw text. Each cohort is reported separately.

## legacy_real11

| Branch | CER V8→V9 | WER V8→V9 | Char errors | Word errors | CER better/same/worse |
|---|---:|---:|---:|---:|---:|
| Raw | 3.09%→3.09% | 7.44%→7.44% | 125→125/4044 | 54→54/726 | 0/11/0 |
| G | 0.91%→0.91% | 3.03%→3.03% | 37→37/4044 | 22→22/726 | 0/11/0 |
| G→S | 0.84%→0.84% | 3.17%→3.17% | 34→34/4044 | 23→23/726 | 0/11/0 |
| G→B | 0.94%→0.94% | 3.31%→3.31% | 38→38/4044 | 24→24/726 | 0/11/0 |
| G→S→B | 0.96%→0.96% | 3.17%→3.17% | 39→39/4044 | 23→23/726 | 0/11/0 |
| G→B→S | 0.96%→0.96% | 3.17%→3.17% | 39→39/4044 | 23→23/726 | 0/11/0 |

## extension_real14

| Branch | CER V8→V9 | WER V8→V9 | Char errors | Word errors | CER better/same/worse |
|---|---:|---:|---:|---:|---:|
| Raw | 2.88%→2.62% | 7.76%→7.06% | 186→169/6449 | 89→81/1147 | 3/10/1 |
| G | 2.88%→2.62% | 7.76%→7.06% | 186→169/6449 | 89→81/1147 | 3/10/1 |
| G→S | 5.50%→2.93% | 10.37%→7.41% | 355→189/6449 | 119→85/1147 | 4/9/1 |
| G→B | 2.62%→2.26% | 7.41%→6.45% | 169→146/6449 | 85→74/1147 | 3/11/0 |
| G→S→B | 6.79%→1.81% | 12.73%→5.93% | 438→117/6449 | 146→68/1147 | 6/8/0 |
| G→B→S | 7.18%→5.66% | 11.77%→9.94% | 463→365/6449 | 135→114/1147 | 3/10/1 |

## mixed3

| Branch | CER V8→V9 | WER V8→V9 | Char errors | Word errors | CER better/same/worse |
|---|---:|---:|---:|---:|---:|
| Raw | 66.82%→66.82% | 83.92%→83.42% | 737→737/1103 | 167→166/199 | 1/1/1 |
| G | 60.20%→61.74% | 79.40%→80.90% | 664→681/1103 | 158→161/199 | 0/2/1 |
| G→S | 15.96%→15.96% | 25.63%→25.63% | 176→176/1103 | 51→51/199 | 0/3/0 |
| G→B | 30.83%→31.10% | 45.73%→44.72% | 340→343/1103 | 91→89/199 | 1/1/1 |
| G→S→B | 13.33%→13.33% | 22.61%→22.61% | 147→147/1103 | 45→45/199 | 0/3/0 |
| G→B→S | 13.60%→13.60% | 22.61%→22.61% | 150→150/1103 | 45→45/199 | 0/3/0 |

## Normalized CER or WER regressions

### charles-g01-tilt-medium-added-mixed / Raw

Character edits 307→309, word edits 61→60, detected rows 4→4.

V8: # that it was | noughting its red time | my-Line , and kept | results were saved

V9: # that | impregned to the Seattle | my-Line , and kept | results were saved

### charles-g01-tilt-medium-added-mixed / G

Character edits 202→219, word edits 48→52, detected rows 9→9.

V8: # been the best of the most recent reading upon | to describe the open window | the most recent appearance in a number of events | to make the same name the lunch | # not been concerned and entry in the | # been announced in an angel colored the | the same sex and the end kept | the announcement of the results were saved . | tomodomoe communities were

V9: # been the best of the most recent reading upon | to describe the open window | a member of the American Parliament of the United States | 1958 59 | # not been considered to the | # been announced in an angel colored the | the same sex and the end kept | the overall results results were saved . | tomodomoe communities were

### charles-g02-tilt-medium-added-mixed / Raw

Character edits 261→259, word edits 62→63, detected rows 8→8.

V8: management and announcement | management | denounce to the Spanish American Americans | the population was reported to be | a similar to the American American American newspaper and | MR. Second baseman general election from the | new Zealand recall the most elected to the | The peace had been sent to Mexico and the

V9: management and announcement | management | denounce to the Spanish American Americans | which must be found here that it was | a similar to the American American American newspaper and | MR. Second baseman general election from the | new Zealand recall the most elected to the | The peace had been sent to Mexico and the

### charles-g02-tilt-medium-added-mixed / G→B

Character edits 253→261, word edits 63→64, detected rows 8→8.

V8: American business and college and public goods | ACCORDING the first appearance of the American House | Additional announcement and announcement | which must also be expanded to ensure the input | REVIEW a huge paper made the promise | MR. France because the way must be more than | management in opposition issues concerned the own | MRAN provisional issues that the federal election

V9: American business and college and public goods | ACCORDING the first appearance of the American House | Additional announcement and announcement | which must also be expanded to ensure the input | REVIEW a huge paper made the promise | ITAN former comprehensive history which has been considered | management in opposition issues concerned the own | MRAN provisional issues that the federal election

### writer1-p08-clear / G→B→S

Character edits 17→26, word edits 9→11, detected rows 9→9.

V8: to small garden stands behind the workshop near the river . | Fresh rain left several bright drops along the wooden fence . | Oliver carried a thin folder through the open side door | The repair session begins at 8.40 and ends at 10.25 . | There are 37 metal rings and 8short wires in storage | look closely at the letters e. c.m. n. and r. | Each written sentence should remain complete from life to right . It | After the meeting we returned every tool to its usual place | It was

V9: A small garden stands behind the workshop near the river . | Fresh rain left several bright drops along the wooden fence . All | Oliver carried a thin folder through the open side door . | The repair session begins at 8.40 and ends at 10.25 . | There are 37 metal rings and 8s short wires in storage . | Look closely at the letters e. c.m. n. and r. | Each written sentence should remain complete from life to right . 1 . | after the marriage returned every deal to the usual place | REP.

### writer1-p08-shadow-hard-dark / Raw

Character edits 29→31, word edits 13→14, detected rows 8→8.

V8: A small garden stands behind the workshop near the river . | " Will think life several bright drops along the wooden fence . | Please created a thin folder through the open side door . | The repair session begins at 8.40 and ends at 10.35 . | There are 97 mental rings and 8's short wires in storage . | book closely at the letters as a , m. n. and r. | Each written sentence should remain complete from life to right . | After the meeting we returned every tool to its usual place .

V9: A small garden stands behind the workshop near the river . | to # it into safe several bright drops along the wooden fence . | Please created a thin folder through the open side door . | The repair session begins at 8.40 and ends at 10.35 . | There are 97 mental rings and 8's short wires in storage . | book closely at the letters as a , m. n. and r. | Each written sentence should remain complete from life to right . | After the meeting we returned every tool to its usual place .

### writer1-p08-shadow-hard-dark / G

Character edits 29→31, word edits 13→14, detected rows 8→8.

V8: A small garden stands behind the workshop near the river . | " Will think life several bright drops along the wooden fence . | Please created a thin folder through the open side door . | The repair session begins at 8.40 and ends at 10.35 . | There are 97 mental rings and 8's short wires in storage . | book closely at the letters as a , m. n. and r. | Each written sentence should remain complete from life to right . | After the meeting we returned every tool to its usual place .

V9: A small garden stands behind the workshop near the river . | to # it into safe several bright drops along the wooden fence . | Please created a thin folder through the open side door . | The repair session begins at 8.40 and ends at 10.35 . | There are 97 mental rings and 8's short wires in storage . | book closely at the letters as a , m. n. and r. | Each written sentence should remain complete from life to right . | After the meeting we returned every tool to its usual place .

### writer1-p09-shadow-soft / G→S

Character edits 46→59, word edits 9→14, detected rows 9→9.

V8: THE COOPERATIONAL REPORT | The morning train arrived beside a narrow covered platform . V.0002 | It's several travelers compared their notes before the next departure . | Emma placed a small camera inside the front pocket of her bag . " | Our tickets show seats , zob. as and . As for this journey - | A round mark and an open curve can be easy to confuse . | The written route passes through Mill Road and Central Avenue . | Please have enough room between neighboring words and numbers . " | We reached the station at 1235 and walked home before lunch .

V9: THE BITS BITS BITS BITS BITS BITS BITS | The morning train arrived beside a narrow covered platform . V.0002 | MR. Several travelers compared their notes before the next departure . | Emma placed a small camera inside the front pocket of her bag . " | Our tickets show seats , zob. as and . As for this journey - | A round mark and an open curve can be easy to confuse . | The written route passes through Mill Road and Central Avenue . | Please have enough room between neighboring words and numbers . " | We reached the station at 1235 and walked home before lunch .

## Raw-text-only regressions

### charles-g02-tilt-medium / G→S→B

Character edits 9→9, word edits 6→6, detected rows 8→8.

V8: After class , he walked through the public garden | A narrow path curved around the shallow pond | Three modern benches stood beside a maple tree | The next bus expected to arrive at 4pm. | I drew a simple map and marked the nearest gate | " My friend composed the map with a street sign | I've returned before the clouds covered the sun | The quiet walk gave us time to discuss our plans

V9: After class , he walked through the public garden | A narrow path curved around the shallow pond | Three modern benches stood beside a maple tree . | The next bus expected to arrive at 4pm. | I drew a simple map and marked the nearest gate | " My friend composed the map with a street sign | I've returned before the clouds covered the sun | The quiet walk gave us time to discuss our plans

### charles-g03-tilt-medium / G

Character edits 0→0, word edits 0→0, detected rows 8→8.

V8: On Friday , our group prepared a small display . | We arranged the cards in two straight rows . | One student checked the names on every card . | Another counted 18 tickets near the entrance- | A " visitor asked how the experiment would work . | We explained the steps without changing the # setup . | The final photograph showed the complete table . | We left a clear record for the following team .

V9: On Friday , our group prepared a small display - | We arranged the cards in two straight rows . | One student checked the names on every card . | Another counted 18 tickets near the entrance- | A " visitor asked how the experiment would work . | We explained the steps without changing the # setup . | The final photograph showed the complete table . | We left a clear record for the following team .

### charles-g03-tilt-medium / G→B

Character edits 0→0, word edits 0→0, detected rows 8→8.

V8: On Friday , our group prepared a small display . | We arranged the cards in two straight rows . | One student checked the names on every card . | Another counted 18 tickets near the entrance- | A " visitor asked how the experiment would work . | We explained the steps without changing the # setup . | The final photograph showed the complete table- | We left a clear record for the following team .

V9: On Friday , our group prepared a small display - | We arranged the cards in two straight rows . | One student checked the names on every card . | Another counted 18 tickets near the entrance- | A " visitor asked how the experiment would work . | We explained the steps without changing the # setup . | The final photograph showed the complete table- | We left a clear record for the following team .

### charles-g03-tilt-strong / G→B

Character edits 13→13, word edits 6→6, detected rows 8→8.

V8: On Friday , our group prepared a small display | We arranged the cards in two straight rows | One student shocked the names on every card . | Another counted is sickers near the entrance . | A a visitor asked how the experiment would work | We explained the steps wishout changing the # Gallup | The final photograph showed the complete table . | We left a clear record for the following team .

V9: On Friday , our group prepared a small display . | We arranged the cards in two straight rows | One student shocked the names on every card . | Another counted is sickers near the entrance . | A a visitor asked how the experiment would work | We explained the steps wishout changing the # Gallup | The final photograph showed the complete table . | We left a clear record for the following team .

### writer1-p09-shadow-soft / G→B→S

Character edits 33→30, word edits 8→8, detected rows 9→9.

V8: topping | The morning train arrived beside a narrow covered platform . " | 1948 Several travelers compared their notes before the next departure . | Emma placed a small camera inside the front pocket of her bag . " | Our tickets show seats zob. as and TS for this journey . | A round mark and an open curve can be easy to confuse . | WHQ - The written route passes through Mill Road and Central Avenue . " | 1800 Place leave enough room between neighboring words and numbers . " | We reached the station at 1235 and walked home before lunch .

V9: GBIF. | The morning train arrived beside a narrow covered platform . " | 1942 " Several travelers compared their notes before the next departure . | Emma placed a small camera inside the front pocket of her bag . " | Our tickets show seats zob. as and TS for this journey . | A round mark and an open curve can be easy to confuse . | WHQ - The written route passes through Mill Road and Central Avenue . " | 1800 Place leave enough room between neighboring words and numbers . " | We reached the station at 1235 and walked home before lunch .

### writer1-p09-shadow-hard / Raw

Character edits 14→14, word edits 7→7, detected rows 8→8.

V8: the morning train arrived beside a narrow covered platform . " | 0 Several travelers compared their notes before the next departure . | A Emma planed a small camera inside the front pocket of her bag- | # Our tickets show seats , zeb. 2is and 7.5. for this- journey- | # A round mark and an open curve can be easy to confuse . | # The written route passes through Mill Road and Central Avenue . | " Please leave enough room between neighboring words and numbers . | " We reached the station at 12525 and walked home before lunch .

V9: " The morning train arrived beside a narrow covered platform . " | 0 Several travelers compared their notes before the next departure . | A Emma planed a small camera inside the front pocket of her bag- | # Our tickets show seats , zeb. 2is and 7.5. for this- journey- | # A round mark and an open curve can be easy to confuse . | # The written route passes through Mill Road and Central Avenue . | " Please leave enough room between neighboring words and numbers . | " We reached the station at 12525 and walked home before lunch .

### writer1-p09-shadow-hard / G

Character edits 14→14, word edits 7→7, detected rows 8→8.

V8: the morning train arrived beside a narrow covered platform . " | 0 Several travelers compared their notes before the next departure . | A Emma planed a small camera inside the front pocket of her bag- | # Our tickets show seats , zeb. 2is and 7.5. for this- journey- | # A round mark and an open curve can be easy to confuse . | # The written route passes through Mill Road and Central Avenue . | " Please leave enough room between neighboring words and numbers . | " We reached the station at 12525 and walked home before lunch .

V9: " The morning train arrived beside a narrow covered platform . " | 0 Several travelers compared their notes before the next departure . | A Emma planed a small camera inside the front pocket of her bag- | # Our tickets show seats , zeb. 2is and 7.5. for this- journey- | # A round mark and an open curve can be easy to confuse . | # The written route passes through Mill Road and Central Avenue . | " Please leave enough room between neighboring words and numbers . | " We reached the station at 12525 and walked home before lunch .

### writer1-p09-shadow-hard / G→B

Character edits 15→15, word edits 6→6, detected rows 8→8.

V8: The morning train arrived beside a narrow covered platform . " | 0 Several travelers compared their notes before the next departure . | A Emma planed a small camera inside the front pocket of her bag- | # Our tickets show seats , zeb. 3is and # for this journey ... | # A round mark and an open curve can be easy to confuse . | # The written route passes through Mill Road and Central Avenue . | " Please leave enough room between neighboring words and numbers . | " We reached the station at 12.35 and walked home before lunch .

V9: " The morning train arrived beside a narrow covered platform . " | 0 Several travelers compared their notes before the next departure . | A Emma planed a small camera inside the front pocket of her bag- | # Our tickets show seats , zeb. 3is and # for this journey ... | # A round mark and an open curve can be easy to confuse . | # The written route passes through Mill Road and Central Avenue . | " Please leave enough room between neighboring words and numbers . | " We reached the station at 12.35 and walked home before lunch .

### writer1-p09-shadow-hard-dark / Raw

Character edits 31→31, word edits 12→12, detected rows 8→8.

V8: the morning train arrived beside a narrow covered platform . " | " Several travellers compared their notes before the next departure . | # Emma placed a small camera inside the front pocket of her bag . | Mr. Our tickets show sees out , are and I'm for this journey . | a. A round mark and an open curve can be easy to confuse . | The written route passes through Mill Road and Central Avenue . | House leave enough room between neighboring words and numbers . | to be reached the station at loss and walked here before lunch .

V9: # the morning train arrived beside a narrow covered platform . " | " Several travellers compared their notes before the next departure . | # Emma placed a small camera inside the front pocket of her bag . | Mr. Our tickets show sees out , are and I'm for this journey . | a. A round mark and an open curve can be easy to confuse . | The written route passes through Mill Road and Central Avenue . | House leave enough room between neighboring words and numbers . | to be reached the station at loss and walked here before lunch .

### writer1-p09-shadow-hard-dark / G

Character edits 31→31, word edits 12→12, detected rows 8→8.

V8: the morning train arrived beside a narrow covered platform . " | " Several travellers compared their notes before the next departure . | # Emma placed a small camera inside the front pocket of her bag . | Mr. Our tickets show sees out , are and I'm for this journey . | a. A round mark and an open curve can be easy to confuse . | The written route passes through Mill Road and Central Avenue . | House leave enough room between neighboring words and numbers . | to be reached the station at loss and walked here before lunch .

V9: # the morning train arrived beside a narrow covered platform . " | " Several travellers compared their notes before the next departure . | # Emma placed a small camera inside the front pocket of her bag . | Mr. Our tickets show sees out , are and I'm for this journey . | a. A round mark and an open curve can be easy to confuse . | The written route passes through Mill Road and Central Avenue . | House leave enough room between neighboring words and numbers . | to be reached the station at loss and walked here before lunch .

### writer1-p09-shadow-hard-dark / G→B

Character edits 25→25, word edits 9→9, detected rows 8→8.

V8: the morning train arrived beside a narrow covered platform . " | " Several travellers compared their notes before the next departure . | " Emma placed a small camera inside the front pocket of her bag . | Mr. Our tickets show sees out , are and I'm for this journey . | a. A round mark and an open curve can be easy to confuse . | The written route passes through Mill Road and Central Avenue . | House leave enough room between neighboring words and numbers . | " We reached the station at loss and walked home before lunch .

V9: # the morning train arrived beside a narrow covered platform . " | " Several travellers compared their notes before the next departure . | " Emma placed a small camera inside the front pocket of her bag . | Mr. Our tickets show sees out , are and I'm for this journey . | a. A round mark and an open curve can be easy to confuse . | The written route passes through Mill Road and Central Avenue . | House leave enough room between neighboring words and numbers . | " We reached the station at loss and walked home before lunch .

### writer1-p09-shadow-hard-dark / G→B→S

Character edits 36→36, word edits 12→12, detected rows 9→9.

V8: 0 0 | The morning train arrived beside a narrow covered platform . " | 1861 " Several travelers compared their notes before the next departure . | # # Emma placed a small camera inside the front pocket of her bag , | " " On Our tickets show seats , Feb. and # for this journey . | " If A round mark and an open curve can be easy to confuse . | # for the written route passes through Mill Road and Central Avenue . | " These leave enough room between neighboring words and numbers . | 1 We reached the station at 12.25 and walked home before lunch .

V9: 0 0 | " The morning train arrived beside a narrow covered platform . " | 1861 " Several travelers compared their notes before the next departure . | # # Emma placed a small camera inside the front pocket of her bag , | " " On Our tickets show seats , Feb. and # for this journey . | " If A round mark and an open curve can be easy to confuse . | # for the written route passes through Mill Road and Central Avenue . | " These leave enough room between neighboring words and numbers . | 1 We reached the station at 12.25 and walked home before lunch .

