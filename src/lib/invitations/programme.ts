type Programme = {
  story: [title: string, body: string, quote: string];
  countdown: string;
  scheduleTitle?: string;
  schedule: [time: string, title: string, detail: string][];
  places: [label: string, address: string][];
  rsvp: [title: string, body: string];
  dress: [title: string, body: string, colors: string[]];
  questions: [question: string, answer: string][];
};
export function examples(input: Programme) {
  const [title, body, quote] = input.story;
  return {
    story: { title, body, quote },
    countdown: { title: input.countdown },
    schedule: {
      title: input.scheduleTitle ?? "Program",
      items: input.schedule.map(([time, title, detail]) => ({
        time,
        title,
        detail,
      })),
    },
    locations: {
      items: input.places.map(([name, address]) => ({
        name,
        address,
        url: "",
      })),
    },
    rsvp: { title: input.rsvp[0], body: input.rsvp[1] },
    dress_code: {
      title: input.dress[0],
      body: input.dress[1],
      colors: input.dress[2],
    },
    faq: {
      items: input.questions.map(([question, answer]) => ({
        question,
        answer,
      })),
    },
  };
}
