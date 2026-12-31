import { inviteUrl } from '../format';
import { InviteLink } from '../InviteLink';

const DEFAULT_INVITE_HINT =
  'Откройте ссылку на телефоне — код комнаты подставится сам. Телефон и этот компьютер должны быть в одной сети Wi-Fi.';

interface RoomInviteProps {
  code: string;
  hint?: string;
}

export function RoomInvite({ code, hint = DEFAULT_INVITE_HINT }: RoomInviteProps) {
  return (
    <>
      <div class="join-code-block">
        <span class="join-label">Код комнаты</span>
        <div class="room-code" aria-label={`Код комнаты ${code}`}>
          {code}
        </div>
      </div>
      <InviteLink url={inviteUrl(code)} hint={hint} />
    </>
  );
}
