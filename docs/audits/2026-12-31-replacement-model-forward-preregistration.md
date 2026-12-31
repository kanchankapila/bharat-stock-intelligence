# Does the replacement model rank better than the published score on lists made after it was frozen? (rules written 31 December 2026, AF-20261230-27)

Written and committed before any graded list exists. On past days the replacement ordered stocks better (rank IC +0.072 against +0.011) and earned
nothing proven after costs (`2026-12-30-replacement-model-preregistration.md`). The owner agreed on 31 December to follow it on paper.

**Why a saved model and one later look, not a nightly job.** A nightly record cannot answer the money question in useful time: at the effect seen,
the 20-session top 50 (t 1.5 in 43 periods) needs about 120 periods, over nine years, and the 5-session one (t 0.4 in 177) longer still. The order question needs
no daily run: the model is fixed today, and the published lists are stored with their time. So there is no new job, table or page.

**Decision it serves.** Horizon 5 sessions: whether the model's order is worth putting to the owner in place of today's order, first of all for skipping weak
stocks. Read by the owner through ledger row AF-20261230-27.

## Frozen today
- Model: the settings of the 30 December study, nothing tuned. 245 sessions from 12 January 2022 to 16 December 2026, last return ending 23 December 2026, 44 inputs.
- Its fingerprint is in `research/out/replacement-model-forward-20261231/model.sha256`. The file `model.pkl` stays on the owner's laptop (copy in `backups/`);
  grading refuses any other file. If both copies are lost, the test is void.

## The test
- Lists: for each session from **31 December 2026** on, the last published list made from 16:00 that day to 09:00 on the next session.
- Stocks with Rs 5 crore or more of median daily value. Bought at the next open, sold at the close 5 sessions after the list. Not bought if locked at that open.
- **One look, when 150 sessions can be graded (about August 2027).** The script refuses earlier.
- **Decides:** mean daily rank IC of the model minus that of the published score, same stocks. It passes with a mean above 0, a calibrated p below 0.025,
  and both halves above 0.
- **Reference only:** top 50 after costs, worst fifth, calm stocks first, and published Buys inside the model's worst fifth against the other Buys.

**A pass** means "ranks better live". It leads to a proposal to the owner, never to an automatic change, and it is not a claim of profit.
**A fail** closes the idea.

## Limits
- 150 sessions are 30 independent periods. If the live effect is what the published lists showed in August to December (+0.040), a pass is about an even chance.
- Inputs are read from the database at grading time, so a later correction of old rows reaches both sides differently: the published score is as it was,
  the model sees corrected inputs. Large repairs of the tables below between now and then must be named in the result.
- The published score may change during the test. It is graded as published.

## Checks done before freezing
On shuffled returns the difference reads +0.001 (p 0.85). A planted difference passes and no difference fails. The list handling gives the same scores as the
30 December study. The panel rebuilt from a shorter pull agrees with the study's panel on all 44 inputs (1,442 stocks, one session).

## Commands (from the repository folder, with `backend-python/venv/Scripts/python.exe`)
```
echo [] > <cache>/none.json
python research/out/news-combinations-20261228/extract.py <cache> <cache>/none.json px,uni,fut,opt,ins,res,dal,rank
python research/out/replacement-model-forward-20261231/forward.py --panel <cache>
python research/out/replacement-model-forward-20261231/forward.py --grade <cache> --real
```
