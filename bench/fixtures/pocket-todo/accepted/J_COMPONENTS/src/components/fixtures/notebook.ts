// The approved mocks' content (plan/design/screens/*.html), shared by the component stories.
import type { ListSummary } from "@/components/ListPanel";

export const LISTS: ListSummary[] = [
  { id: 1, name: "Inbox", active: 3 },
  { id: 2, name: "Birthday party for Nana: food and gifts", active: 5 },
  { id: 3, name: "Home", active: 1 },
  { id: 4, name: "Work", active: 2 },
];

export const INBOX_ID = 1;
export const WORK_ID = 4;

export const LONG_LIST_NAME = "Birthday party for Nana: food and gifts";

export const TODOS = [
  { id: 1, title: "Send Q4 budget draft to Priya", done: false },
  { id: 2, title: "Book room for Thursday retro", done: true },
  {
    id: 3,
    title:
      "Review Amara's pull request on the export screen, then reply with two questions about the date format",
    done: false,
  },
  { id: 4, title: "Renew laptop charger order", done: true },
];

export const DRAFT = "Call the plumber about the boiler";
