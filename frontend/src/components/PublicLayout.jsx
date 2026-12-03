import { Outlet } from "react-router-dom";
import Footer from "./Footer";
import Navbar from "./Navbar";

export default function PublicLayout() {
  return (
    <div className="marketplace-shell">
      <Navbar />
      <main className="marketplace-main">
        <Outlet />
      </main>
      <Footer />
    </div>
  );
}
