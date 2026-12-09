import { redirect } from "next/navigation";

/** Flask sends each family role here after sign-in. */
export default function Dashboard() {
  redirect("/portal/overview");
}
