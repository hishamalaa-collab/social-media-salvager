# Use a different to-do app

TickTick is the only phone route built in. SMS needs only three things from a to-do app to use it instead:

1. read the open tasks in one list,
2. read each task's note (and its tags, if it has them),
3. mark a task done.

Most to-do apps with a public API can do all three. Adding one is a small piece of Python in `salvager/connectors/`. The TickTick connector, `salvager/connectors/ticktick.py`, is the worked example; the steps are:

1. Make `salvager/connectors/yourapp.py` with a class built on `Connector` (in `salvager/connectors/__init__.py`), giving it `open_tasks`, `mark_done`, `is_set_up`, `setup` and `describe`.
2. In `setup`, have each person register their own app with the service and sign in with their own account. Keep the sign-in in a file in the SMS app folder, never in the captures folder, and ship no keys.
3. Raise `SignInNeeded` with a plain sentence when the service refuses the sign-in, so SMS can say so on `--status`.
4. Add it to `get` and `CONNECTORS` in `salvager/connectors/__init__.py`, and a `--yourapp` command in `salvager/cli.py` like `--ticktick`.
5. Test it with a stand-in, as `FakeApp` does in `tests/test_salvager.py`.

Only TickTick is built in.
