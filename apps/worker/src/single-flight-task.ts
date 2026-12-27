export function singleFlightTask(
  task: () => Promise<void>,
  report: (error: unknown) => void,
) {
  let running = false;
  return async () => {
    if (running) return;
    running = true;
    try {
      await task();
    } catch (error) {
      report(error);
    } finally {
      running = false;
    }
  };
}
