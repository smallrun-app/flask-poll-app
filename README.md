# Poll app

[![Deploy to SmallRun](https://www.smallrun.app/deploy-button.svg)](https://console.smallrun.app/deploy?repo=https://github.com/smallrun-app/flask-poll-app)

A small poll app made with Flask and SQLite, ready to deploy on
[SmallRun](https://www.smallrun.app).

- Anyone can see the polls, newest first, and the results of each poll.
- A signed-in person can create a poll with 2 to 6 options, vote once in each
  poll, change their vote, and close a poll they created.

SmallRun signs people in and sends who they are in the `X-SmallRun-User-*`
request headers, so the app has no login of its own.

## Deploy your own copy

Click the button at the top, or tell your agent:

> Clone https://github.com/smallrun-app/flask-poll-app and deploy it to SmallRun. Follow https://www.smallrun.app/AGENTS.md.

- The copy runs in your own SmallRun account and uses your free trial or one of your app slots.
- A new app is public: anyone can open it. To let in only the people you invite, make it private in the console or with `smallrun visibility private`.
- An agent wrote this app from one prompt: see [PROMPT.md](PROMPT.md).

## Run it locally

You need Python 3.12.

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements-dev.txt
python app.py
```

Open http://127.0.0.1:8080. In a browser you are a visitor who has not signed
in: the sign-in link works only on SmallRun. The data is in `data/polls.db`;
set `DATABASE_PATH` to keep it somewhere else.

## Run the tests

```sh
python -m pytest
```

## Try it as a signed-in person

Locally, send the headers yourself. Every form needs the CSRF token of the
person, which is in the page of the form:

```sh
APP=http://127.0.0.1:8080
ANN=(-H "X-SmallRun-User-Id: ann" -H "X-SmallRun-User-Name: Ann")
TOKEN=$(curl -s "${ANN[@]}" $APP/polls/new | sed -n 's/.*name="csrf_token" value="\([^"]*\)".*/\1/p')

# Create a poll. The Location header in the answer is its address.
curl -i "${ANN[@]}" $APP/polls/new -d csrf_token=$TOKEN \
  --data-urlencode "question=Tea or coffee?" -d option=Tea -d option=Coffee

# Vote for the first option of poll 1, see the results, and close the poll.
curl -i "${ANN[@]}" $APP/polls/1/vote -d csrf_token=$TOKEN -d option=1
curl "${ANN[@]}" $APP/polls/1
curl -i "${ANN[@]}" $APP/polls/1/close -d csrf_token=$TOKEN
```

On SmallRun these headers cannot be faked: SmallRun removes the ones a client
sends.
