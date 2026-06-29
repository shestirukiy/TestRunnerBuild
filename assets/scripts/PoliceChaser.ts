import { _decorator, CCFloat, Component, Enum, find, Node, Vec3 } from 'cc';
import { GameManager } from './GameManager';
import { GameTime } from './GameTime';
import { Player } from './Player';
import { ByeOverlay } from './ByeOverlay';
import { SellBonusOverlay } from './SellBonusOverlay';

const { ccclass, property } = _decorator;

export enum PoliceChaserMovementMode {
    CatchUpOnly,
    FollowPlayerSpeed,
}

@ccclass('PoliceChaser')
export class PoliceChaser extends Component {
    @property({
        type: Node,
        displayName: 'Player',
        tooltip: 'Если не назначено, будет найден Canvas/Player',
    })
    playerNode: Node | null = null;

    @property({
        type: Enum(PoliceChaserMovementMode),
        displayName: 'Movement Mode',
        tooltip: 'Catch Up Only: коп приближается только при замедлении игрока. Follow Player Speed: коп всегда бежит со скоростью игрока.',
    })
    movementMode = PoliceChaserMovementMode.FollowPlayerSpeed;

    @property({
        type: CCFloat,
        displayName: 'Catch Up Multiplier',
        tooltip: '1 = коп приближается ровно на разницу между нормальной и текущей скоростью игрока.',
    })
    catchUpMultiplier = 1;

    @property({
        type: CCFloat,
        displayName: 'Min Distance To Player',
        tooltip: 'Минимальная дистанция по X, ближе которой коп не подходит, чтобы не перегонять игрока.',
    })
    minDistanceToPlayer = 120;

    private player: Player | null = null;

    update(deltaTime: number) {
        if (!GameManager.gameStarted || GameManager.isGamePaused) return;
        if (SellBonusOverlay.isActive || ByeOverlay.isActive) return;

        const player = this.getPlayer();
        if (!player) return;

        const normalPlayerSpeed = player.getNormalSpeedX();
        const baseFollowSpeed = this.movementMode === PoliceChaserMovementMode.FollowPlayerSpeed
            ? player.speedX
            : 0;
        const catchUpSpeed = Math.max(0, normalPlayerSpeed - player.speedX) * Math.max(0, this.catchUpMultiplier);
        const totalSpeed = baseFollowSpeed + catchUpSpeed;
        if (totalSpeed <= 0) return;

        this.moveTowardsPlayer(player, totalSpeed * GameTime.delta(deltaTime));
    }

    private getPlayer() {
        if (this.player && this.player.isValid) {
            return this.player;
        }

        const node = this.playerNode && this.playerNode.isValid
            ? this.playerNode
            : find('Canvas/Player');

        this.player = node?.getComponent(Player) ?? null;
        return this.player;
    }

    private moveTowardsPlayer(player: Player, distance: number) {
        const currentWorldPosition = this.node.getWorldPosition(new Vec3());
        const playerWorldPosition = player.node.getWorldPosition(new Vec3());
        const maxAllowedX = playerWorldPosition.x - Math.max(0, this.minDistanceToPlayer);
        const nextX = Math.min(currentWorldPosition.x + distance, maxAllowedX);

        if (nextX <= currentWorldPosition.x) return;

        this.node.setWorldPosition(new Vec3(nextX, currentWorldPosition.y, currentWorldPosition.z));
    }
}
