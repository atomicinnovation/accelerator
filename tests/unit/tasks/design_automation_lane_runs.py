def the_run_of(context, matching):
    [run] = [
        call for call in context.run.call_args_list if matching(call.args[0])
    ]
    return run


def suite_run(context):
    return the_run_of(
        context, lambda command: command.startswith("node --test")
    )


def warm_up_run(context):
    return the_run_of(
        context, lambda command: command.endswith("/run-browser-warm-up.js")
    )
