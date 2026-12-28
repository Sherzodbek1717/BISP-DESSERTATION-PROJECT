# Primary research: survey and interview guide

PID objective: *"Online survey of at least 40 dispatchers and small fleet owners, supported by a few
interviews, to confirm the need and the required features."*

The questionnaire is a Google Form for dispatchers and owners of small carriers. WIUT asks for an ethics review
through the supervisor before primary data is collected. Each question is linked to the problem or the requirement
that it tests (see [traceability.md](traceability.md)), so no question is asked without a use for the answer.

## Participant information (first page of the form)

> This survey is part of a final-year Business Information Systems project at Westminster
> International University in Tashkent. It asks how dispatchers find, judge, and manage loads for
> small US carriers, and takes about 5 minutes. It is anonymous: do not include your name, company
> name, or MC number; results are reported only as totals and anonymous quotes. There are no known
> risks beyond your time, and no payment. Taking part is voluntary, you can stop at any time before
> submitting, and deciding not to take part has no effect on any work or personal relationship.
> Answers cannot be removed after submission because they are anonymous. Answers are seen only by
> the student and the supervisor, used only for this project, and deleted after it is marked.
> Questions or complaints: [student email]; or the supervisor, [supervisor name and email].

## Questionnaire

The questions are shortened here; the form has the full wording. "Several" means that more than one answer can be ticked.

| No. | Question | Answers | What it tests |
|---|---|---|---|
| 1 | I am 18 or older, have read the information, and agree to take part | Yes, no | Consent |
| 2 | What is your role? | Dispatcher, owner-operator, fleet owner or carrier manager, other | Groups |
| 3 | Do you work with US trucking loads? | Yes, no | Screening |
| 4 | How many trucks do you dispatch or own? | 1, 2 to 5, 6 to 10, 11 or more | Target group (1–5) |
| 5 | Where are you based? | Uzbekistan, United States, other country | Remote work |
| 6 | How long have you been dispatching? | Less than 1 year, 1 to 2, 3 to 5, more than 5 | Groups |
| 7 | Which tools do you use to find loads? | Several: DAT One, Truckstop, 123Loadboard, broker emails, AI tool, other | Problem 1: several boards |
| 8 | Where do you keep records of booked loads? | Several: TMS, spreadsheet, paper, chat apps, no records | Problem 3: typing again |
| 9 | How do drivers send you status updates? | Several: Telegram, WhatsApp, SMS, phone calls, driver app | Problem 4: scattered updates |
| 10 | Do you include the empty miles when you judge a rate? | Always, sometimes, rarely or never | Problem 2: guessed profit |
| 11 | How do you decide if a load is worth taking? | In my head, calculator or spreadsheet, software, experience | Problem 2: guessed profit |
| 12 | How many emails or calls to brokers do you make per day? | 0 to 10, 11 to 30, 31 to 60, more than 60 | FR14, FR15 |
| 13 | What takes the most time in your working day? | Open answer | New needs |
| 14 | How useful would each feature be? | One row for each planned feature, 1 (not useful) to 5 (very useful) | FR6–FR8, FR11–FR16 |
| 15 | Would you trust an email written by AI if you could check it? | Yes, maybe, no | Trust |
| 16 | Would you let an AI agent phone brokers? | Yes, only with my approval for each call, no | Trust |
| 17 | What do you pay for dispatch software now? | Nothing, under $50, $50–150, more than $150 per month | Price |
| 18 | What is the most you would pay? | Only if free, up to $25, $25–75, more than $75 per month | Business model |
| 19 | What would stop you from using a new dispatch tool? | Several: price, learning time, no trust in AI, current tools are enough, privacy | Adoption |
| 20 | Is there anything else a tool like this must do? | Open answer | New needs |

## Interview guide (20–30 minutes each)

The PID promises a few interviews; the module guidance suggests 10–20 for a product sold to businesses. The
participants are experienced dispatchers or fleet owners. They receive the same information as above and are asked
before anything is recorded.

1. Please describe how you found and booked your last load, step by step.
2. Where do things go wrong, and what takes the most time?
3. How do you decide whether a rate is good? Can you show it with an example, without names?
4. How do you keep track of loads and of messages from drivers today?
5. *(After a short demonstration of Sean AI)* What would you use, what would you never use, and why?
6. What would stop you from changing your current tools?

## Analysis

`python scripts/analyse_survey.py responses.csv` reads the export of the form. It keeps only the people who agreed to
take part and who work with US loads, and writes the counts, percentages, feature scores, charts, and open answers to
the folder `survey_results`. Every number comes from the file.

- **Need:** records in spreadsheets or chats (question 8) and rates judged without empty miles (question 10) test the problem statement.
- **Priorities:** the average score of each feature (question 14) is compared with what was built.
- **Target group:** carriers with 1–5 trucks are compared with larger fleets (question 4). Small groups are described and not tested for significance.
- **Price:** the most that people would pay (question 18) is compared with what they pay now (question 17).
- **Interviews:** the notes are coded and grouped into themes, and the themes are compared with the survey.
- **Limits:** the report states the number of answers, how people were found, and that the sample is not random.
