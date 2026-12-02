import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";

/** 再生を始める前の確かめ。キーとタップが、前面のウィンドウに届くことを知らせる */
export function ConfirmRunDialog({
  name,
  isOpen,
  onStart,
  onCancel,
}: {
  name: string;
  isOpen: boolean;
  onStart: () => void;
  onCancel: () => void;
}) {
  return (
    <AlertDialog
      open={isOpen}
      onOpenChange={(isNextOpen) => {
        if (!isNextOpen) onCancel();
      }}
    >
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle className="whitespace-pre-wrap break-all">
            手順「{name}」を再生しますか
          </AlertDialogTitle>
          <AlertDialogDescription asChild>
            <div className="space-y-2">
              <p>
                再生を始めると、この端末で、手順の操作（キー・タップ）がそのまま送られます。
              </p>
              <p>
                キーは前面のウィンドウ（このブラウザのことがあります）に届き、タップはその位置に表示されているものに届きます。
              </p>
              <p>
                手順の初めに、テストするアプリのウィンドウをタップする操作を置くと、そのウィンドウが前面になります。
              </p>
            </div>
          </AlertDialogDescription>
        </AlertDialogHeader>
        <AlertDialogFooter>
          <AlertDialogCancel>取りやめる</AlertDialogCancel>
          <AlertDialogAction onClick={onStart}>始める</AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
}
