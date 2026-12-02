import PortfolioLab from "@/components/PortfolioLab";
import { notFound } from "next/navigation";
export default async function Service({params}: {params: Promise<{id: string}>}) {
  const {id} = await params;
  if (!/^s[1-5]$/.test(id)) notFound();
  return <PortfolioLab initialService={id} />;
}
