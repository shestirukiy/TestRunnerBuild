import { Collider2D, Node, RigidBody2D } from 'cc';
import { Coin } from './Coin';

export function prepareMoneyPrefabForSpawn(
    root: Node,
    options?: { disableCoinLogic?: boolean; removePhysics?: boolean },
) {
    root.active = false;

    if (options?.removePhysics) {
        for (const rigidBody of [...root.getComponentsInChildren(RigidBody2D)]) {
            rigidBody.destroy();
        }

        for (const collider of [...root.getComponentsInChildren(Collider2D)]) {
            collider.destroy();
        }
    } else {
        for (const rigidBody of root.getComponentsInChildren(RigidBody2D)) {
            rigidBody.enabled = false;
        }

        for (const collider of root.getComponentsInChildren(Collider2D)) {
            collider.enabled = false;
        }
    }

    if (options?.disableCoinLogic !== false) {
        const coin = root.getComponent(Coin) ?? root.getComponentInChildren(Coin);
        if (coin) {
            coin.enabled = false;
        }
    }
}

export function activateSpawnedMoneyNode(root: Node) {
    if (root?.isValid) {
        root.active = true;
    }
}
