"""Orchestrate the interactive reaction-wheel sizing console."""

from interface.console import Back, Console


def main() -> None:
    console = Console()
    stages = (
        console.configure_rocket,
        console.configure_fins,
        console.configure_wheel,
        console.configure_conditions,
    )
    console.start()

    try:
        config: dict = {}
        step = 0
        while True:
            if step < len(stages):
                try:
                    stages[step](config)
                    step += 1
                except Back:
                    if step == 0:
                        if console.confirm_exit():
                            return
                    else:
                        step -= 1
                except ValueError as error:
                    console.show_error("Error", error)
            else:
                action = console.review(config)
                if action == "0":
                    return
                if action == "back":
                    step = len(stages) - 1
                elif action == "run":
                    try:
                        console.run(config)
                    except (ValueError, OverflowError, ZeroDivisionError) as error:
                        console.show_error("Calculation error", error)
                    console.wait_for_enter()
                else:
                    step = int(action) - 1
    except (KeyboardInterrupt, EOFError):
        console.show_program_ended()


if __name__ == "__main__":
    main()
