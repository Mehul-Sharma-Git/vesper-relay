# APP_TEST broken variant

Promise it breaks: Unit tests pass; a disabled button does nothing (seed button.test.tsx).

Change: change.patch makes Button pass disabled={false} after the caller's props, so the Disabled story's button can be clicked.

Evidence: [inferred] the test 'does nothing while disabled' fails; not run here. The longer line may also trip APP_FORMAT, which is not this check's concern.
