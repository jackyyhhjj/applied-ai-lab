import { Navigate, Route, Routes } from "react-router-dom";
import { HomePage } from "./pages/HomePage";
import { CreateVotePage } from "./pages/CreateVotePage";
import { VoteListPage } from "./pages/VoteListPage";
import { VoteDetailPage } from "./pages/VoteDetailPage";
import { VoteResultPage } from "./pages/VoteResultPage";
import { CreateSuccessPage } from "./pages/CreateSuccessPage";
import { VoteEndedPage } from "./pages/VoteEndedPage";
import { NotFoundPage } from "./pages/NotFoundPage";

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<HomePage />} />
      <Route path="/create" element={<CreateVotePage />} />
      <Route path="/create/success/:voteId" element={<CreateSuccessPage />} />
      <Route path="/votes" element={<VoteListPage />} />
      <Route path="/vote/:voteId" element={<VoteDetailPage />} />
      <Route path="/vote/:voteId/result" element={<VoteResultPage />} />
      <Route path="/ended/:voteId" element={<VoteEndedPage />} />
      <Route path="/404" element={<NotFoundPage />} />
      <Route path="*" element={<Navigate to="/404" replace />} />
    </Routes>
  );
}
