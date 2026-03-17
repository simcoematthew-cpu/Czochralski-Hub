"""
Czochralski Hub: RL Auctioneer (DQN)

Implements Deep Q-Network for inference auction optimization.
Uses numpy only (no deep learning frameworks) to demonstrate
understanding of algorithm internals.

Trains agent to set clearing price and precision mode to maximize
revenue, utilization, and profit margin.
"""

import numpy as np
import math
import random
import collections
import json
import os

# === Imports from constants.py and simulations.py ===
from constants import (
    CS3_COUNT,
    PEAK_FACILITY_TPS,
    DEFAULT_UTILIZATION,
    EFFECTIVE_TPS,
    SECONDS_PER_YEAR,
    ANNUAL_FIXED_COST,
    ANNUAL_MILLIONS,
    COST_FLOOR,
    CLEARING_PRICE,
)
from simulations import (
    generate_poisson_arrivals,
    analyze_arrivals,
)

# === Action Space ===
# Discrete actions combining clearing price levels × precision modes
# 8 price levels × 4 precision modes = 32 discrete actions

PRICE_LEVELS = [0.10, 0.15, 0.20, 0.25, 0.30, 0.40, 0.50, 0.75]
PRECISION_MODES = ['FP16', 'FP8', 'INT8', 'INT4']

# Combined action space: 8 prices × 4 precisions = 32 actions
ACTION_SPACE = []
for price in PRICE_LEVELS:
    for mode in PRECISION_MODES:
        ACTION_SPACE.append((price, mode))

NUM_ACTIONS = len(ACTION_SPACE)  # 48 (12 prices x 4 precisions)
STATE_DIM = 8


# === Environment: InferenceAuctionEnv ===

class InferenceAuctionEnv:
    """
    Simulates one timestep of inference facility auction.

    Each timestep = 1 minute of facility operation.
    The agent observes demand conditions and chooses pricing/precision actions.
    The environment resolves to auction and returns reward.
    """

    def __init__(self, demand_regime='mixed', seed=None):
        """
        demand_regime: 'low', 'moderate', 'saturated', or 'mixed'
        'mixed' randomly samples regime each episode (realistic — demand varies)
        """
        self.rng = random.Random(seed)
        self.demand_regime = demand_regime
        self.timestep = 0
        self.max_timesteps = 60  # 1-hour episode (60 one-minute steps)

        # Demand regime parameters
        # These match calibrated values in generate_report.py's
        # run_stochastic_demand_simulation() — arrival rates tuned so that:
        #   Low -> ~0.6x queue pressure
        #   Moderate -> ~1.1x queue pressure
        #   Saturated -> ~3.0x queue pressure
        self.regime_params = {
            'low':       {'arrival_rate': 20,  'mean_tps': 50_000, 'mean_bid': 0.15},
            'moderate': {'arrival_rate': 37, 'mean_tps': 50_000, 'mean_bid': 0.25},
            'saturated': {'arrival_rate': 100, 'mean_tps': 50_000, 'mean_bid': 0.40},
        }

    def reset(self):
        """Reset environment for new episode. Returns initial state."""
        self.timestep = 0
        self.episode_revenue = 0.0
        self.episode_tokens_served = 0
        self.episode_rejected = 0

        # If mixed regime, sample one for this episode
        if self.demand_regime == 'mixed':
            self.current_regime = self.rng.choices(
                ['low', 'moderate', 'saturated'],
                weights=[0.25, 0.50, 0.25]
            )[0]
        else:
            self.current_regime = self.demand_regime

        # Generate first batch of arrivals
        self._generate_arrivals()
        return self._get_state()

    def _generate_arrivals(self):
        """
        Generate Poisson arrivals for current timestep (1 minute).
        Uses imported generate_poisson_arrivals() from generate_report.py.
        """
        params = self.regime_params[self.current_regime]
        step_seed = hash((self.rng.random(), self.timestep)) % (2**31)
        self.current_arrivals = generate_poisson_arrivals(
            arrival_rate_per_second=params['arrival_rate'],
            duration_seconds=60,
            mean_tps_per_request=params['mean_tps'],
            mean_bid_per_million=params['mean_bid'],
            seed=step_seed
        )

    def _get_state(self):
        """
        Build state vector from current arrivals.

        State features (8-dimensional):
        0: queue_pressure (total_requested / peak_capacity), clipped [0, 5]
        1: mean_bid ($/1M tokens), clipped [0, 2.0]
        2: std_bid (bid volatility), clipped [0, 1.0]
        3: num_bids (normalized by 200), clipped [0, 3.0]
        4: high_value_fraction (bids > $0.30 as fraction of total)
        5: current_timestep / max_timesteps (time progress)
        6: cumulative_utilization (tokens served / tokens possible so far)
        7: cumulative_revenue_rate ($/minute average so far, scaled)
        """
        arrivals = self.current_arrivals

        if not arrivals:
            return np.zeros(STATE_DIM)

        total_tps = sum(a['tps'] for a in arrivals)
        bids = [a['bid_per_million'] for a in arrivals]

        queue_pressure = min(total_tps / PEAK_FACILITY_TPS, 5.0)
        mean_bid = min(np.mean(bids), 2.0)
        std_bid = min(np.std(bids), 1.0)
        num_bids_norm = min(len(arrivals) / 200.0, 3.0)
        high_value_frac = sum(1 for b in bids if b > 0.30) / len(bids)
        time_progress = self.timestep / self.max_timesteps

        tokens_possible = EFFECTIVE_TPS * 60 * max(self.timestep, 1)
        cum_util = min(self.episode_tokens_served / tokens_possible, 1.0) if tokens_possible > 0 else 0
        minutes_elapsed = max(self.timestep, 1)
        cum_revenue_rate = self.episode_revenue / minutes_elapsed / 1000.0

        return np.array([
            queue_pressure, mean_bid, std_bid, num_bids_norm,
            high_value_frac, time_progress, cum_util, min(cum_revenue_rate, 5.0)
        ])

    def step(self, action):
        """
        Execute one timestep with agent's action.

        action: integer index into ACTION_SPACE
        Returns: (next_state, reward, done, info)
        """
        clearing_price, precision_mode = ACTION_SPACE[action]

        # Determine effective capacity based on precision mode
        # These multipliers match generate_report.py's run_dpq_simulation()
        precision_multipliers = {
            'FP16': 1.0,
            'FP8': 1.5,
            'INT8': 2.0,
            'INT4': 4.0,
        }
        effective_capacity_tps = EFFECTIVE_TPS * precision_multipliers[precision_mode]

        # Accept bids above clearing price, sorted by bid descending (highest first)
        sorted_arrivals = sorted(self.current_arrivals,
                                  key=lambda a: a['bid_per_million'], reverse=True)

        accepted_tps = 0
        revenue_this_step = 0.0
        tokens_served = 0
        rejected = 0

        for a in sorted_arrivals:
            if a['bid_per_million'] < clearing_price:
                rejected += 1
                continue
            if accepted_tps + a['tps'] > effective_capacity_tps:
                rejected += 1
                continue
            accepted_tps += a['tps']
            tokens_in_minute = a['tps'] * 60
            # All accepted bids pay at clearing price (uniform-price auction)
            revenue_this_step += clearing_price * (tokens_in_minute / 1_000_000)
            tokens_served += tokens_in_minute

        # Update episode accumulators
        self.episode_revenue += revenue_this_step
        self.episode_tokens_served += tokens_served
        self.episode_rejected += rejected

        # Calculate reward
        utilization = accepted_tps / effective_capacity_tps if effective_capacity_tps > 0 else 0

        # Reward components:
        # 1. Revenue (primary, scaled to ~0-10 range)
        revenue_reward = revenue_this_step / 10.0

        # 2. Utilization bonus (want >80%)
        util_bonus = 2.0 * (utilization - 0.5) if utilization > 0.5 else -2.0

        # 3. Price above cost floor (margin quality)
        margin = (clearing_price - COST_FLOOR) / COST_FLOOR
        margin_bonus = min(margin, 2.0)

        # 4. Precision penalty (lower quality has cost)
        precision_penalty = {
            'FP16': 0.0,
            'FP8': -0.2,
            'INT8': -0.5,
            'INT4': -1.5,
        }[precision_mode]

        # 5. Rejection penalty (missed high-value opportunities)
        rejection_penalty = -0.01 * rejected

        reward = revenue_reward + util_bonus + margin_bonus + precision_penalty + rejection_penalty

        # Advance timestep
        self.timestep += 1
        done = self.timestep >= self.max_timesteps

        if not done:
            self._generate_arrivals()

        info = {
            'revenue': revenue_this_step,
            'utilization': utilization,
            'clearing_price': clearing_price,
            'precision_mode': precision_mode,
            'accepted_tps': accepted_tps,
            'rejected': rejected,
            'regime': self.current_regime,
        }

        next_state = self._get_state() if not done else np.zeros(STATE_DIM)
        return next_state, reward, done, info


# === DQN Agent (numpy only) ===

class DQNAgent:
    """
    Deep Q-Network using numpy only.

    Architecture: 8 -> 64 -> 64 -> 32 (three-layer feedforward)
    Activation: ReLU
    Optimizer: SGD with gradient clipping
    """

    def __init__(self, state_dim=STATE_DIM, num_actions=NUM_ACTIONS,
                 hidden1=64, hidden2=64, lr=0.001, gamma=0.99,
                 epsilon_start=1.0, epsilon_end=0.05, epsilon_decay=0.995,
                 buffer_size=10000, batch_size=32, target_update_freq=100,
                 seed=42):
        self.rng = np.random.RandomState(seed)
        self.num_actions = num_actions
        self.gamma = gamma
        self.lr = lr
        self.batch_size = batch_size
        self.target_update_freq = target_update_freq

        # Epsilon-greedy
        self.epsilon = epsilon_start
        self.epsilon_end = epsilon_end
        self.epsilon_decay = epsilon_decay

        # Initialize weights (Xavier initialization)
        self.W1 = self.rng.randn(state_dim, hidden1) * np.sqrt(2.0 / state_dim)
        self.b1 = np.zeros(hidden1)
        self.W2 = self.rng.randn(hidden1, hidden2) * np.sqrt(2.0 / hidden1)
        self.b2 = np.zeros(hidden2)
        self.W3 = self.rng.randn(hidden2, num_actions) * np.sqrt(2.0 / hidden2)
        self.b3 = np.zeros(num_actions)

        # Target network (copy of main)
        self.W1_target = self.W1.copy()
        self.b1_target = self.b1.copy()
        self.W2_target = self.W2.copy()
        self.b2_target = self.b2.copy()
        self.W3_target = self.W3.copy()
        self.b3_target = self.b3.copy()

        # Replay buffer
        self.buffer = collections.deque(maxlen=buffer_size)
        self.train_step_count = 0

    def _forward(self, state, use_target=False):
        """Forward pass. Returns Q-values for all actions and activations for backprop."""
        W1, b1 = (self.W1_target, self.b1_target) if use_target else (self.W1, self.b1)
        W2, b2 = (self.W2_target, self.b2_target) if use_target else (self.W2, self.b2)
        W3, b3 = (self.W3_target, self.b3_target) if use_target else (self.W3, self.b3)

        h1 = np.maximum(state @ W1 + b1, 0)  # ReLU
        h2 = np.maximum(h1 @ W2 + b2, 0)     # ReLU
        q_values = h2 @ W3 + b3
        return q_values, (h1, h2)

    def select_action(self, state):
        """Epsilon-greedy action selection."""
        if self.rng.random() < self.epsilon:
            return self.rng.randint(self.num_actions)
        q_values, _ = self._forward(state)
        return int(np.argmax(q_values))

    def select_action_greedy(self, state):
        """Greedy action selection (for evaluation)."""
        q_values, _ = self._forward(state)
        return int(np.argmax(q_values))

    def store_transition(self, state, action, reward, next_state, done):
        """Store transition in replay buffer."""
        self.buffer.append((state.copy(), action, reward, next_state.copy(), done))

    def train_batch(self):
        """Sample batch from buffer and do one SGD step via manual backprop."""
        if len(self.buffer) < self.batch_size:
            return 0.0

        # Sample batch
        indices = self.rng.choice(len(self.buffer), self.batch_size, replace=False)
        batch = [self.buffer[i] for i in indices]

        states = np.array([t[0] for t in batch])
        actions = np.array([t[1] for t in batch])
        rewards = np.array([t[2] for t in batch])
        next_states = np.array([t[3] for t in batch])
        dones = np.array([t[4] for t in batch], dtype=float)

        # Forward pass (main network)
        q_values, (h1, h2) = self._forward(states)

        # Forward pass (target network) for next states
        q_next, _ = self._forward(next_states, use_target=True)
        q_next_max = np.max(q_next, axis=1)

        # TD targets
        targets = rewards + self.gamma * q_next_max * (1 - dones)

        # Current Q-values for taken actions
        q_current = q_values[np.arange(self.batch_size), actions]

        # TD error
        td_error = q_current - targets
        loss = np.mean(td_error ** 2)

        # === Manual backprop ===
        dQ = np.zeros_like(q_values)
        dQ[np.arange(self.batch_size), actions] = 2 * td_error / self.batch_size

        # Layer 3
        dW3 = h2.T @ dQ
        db3 = np.sum(dQ, axis=0)
        dh2 = dQ @ self.W3.T
        dh2 = dh2 * (h2 > 0)  # ReLU backward

        # Layer 2
        dW2 = h1.T @ dh2
        db2 = np.sum(dh2, axis=0)
        dh1 = dh2 @ self.W2.T
        dh1 = dh1 * (h1 > 0)  # ReLU backward

        # Layer 1
        dW1 = states.T @ dh1
        db1 = np.sum(dh1, axis=0)

        # Gradient clipping
        max_grad = 1.0
        for grad in [dW1, db1, dW2, db2, dW3, db3]:
            np.clip(grad, -max_grad, max_grad, out=grad)

        # SGD update
        self.W1 -= self.lr * dW1
        self.b1 -= self.lr * db1
        self.W2 -= self.lr * dW2
        self.b2 -= self.lr * db2
        self.W3 -= self.lr * dW3
        self.b3 -= self.lr * db3

        # Update target network periodically
        self.train_step_count += 1
        if self.train_step_count % self.target_update_freq == 0:
            self.W1_target, self.b1_target = self.W1.copy(), self.b1.copy()
            self.W2_target, self.b2_target = self.W2.copy(), self.b2.copy()
            self.W3_target, self.b3_target = self.W3.copy(), self.b3.copy()

        # Decay epsilon
        self.epsilon = max(self.epsilon_end, self.epsilon * self.epsilon_decay)

        return loss


# === Static Baseline Agent ===

class StaticBaselineAgent:
    """
    Current static policy:
    - Fixed clearing price: $0.30/1M tokens (CLEARING_PRICE from generate_report.py)
    - DPQ: pressure < 0.4 -> FP16, < 0.6 -> FP8, < 0.8 -> INT8, else -> INT4
    These thresholds match generate_report.py's run_dpq_simulation().
    """

    def select_action(self, state):
        queue_pressure = state[0]
        price = CLEARING_PRICE  # $0.30 (imported)

        if queue_pressure < 0.4:
            mode = 'FP16'
        elif queue_pressure < 0.6:
            mode = 'FP8'
        elif queue_pressure < 0.8:
            mode = 'INT8'
        else:
            mode = 'INT4'

        # Find matching action index
        best_idx = 0
        best_dist = float('inf')
        for i, (p, m) in enumerate(ACTION_SPACE):
            if m == mode:
                dist = abs(p - price)
                if dist < best_dist:
                    best_dist = dist
                    best_idx = i
        return best_idx


# === Training Loop ===

def train_dqn(num_episodes=2000, eval_interval=100, eval_episodes=20, seed=42):
    """
    Train DQN agent and periodically evaluate against static baseline.
    Returns training history, trained agent, and baseline agent.
    """
    env = InferenceAuctionEnv(demand_regime='mixed', seed=seed)
    agent = DQNAgent(seed=seed)
    baseline = StaticBaselineAgent()

    history = {
        'episode_rewards': [],
        'episode_revenues': [],
        'losses': [],
        'epsilons': [],
        'eval_rl_rewards': [],
        'eval_baseline_rewards': [],
        'eval_rl_revenues': [],
        'eval_baseline_revenues': [],
        'eval_episodes': [],
    }

    for episode in range(num_episodes):
        state = env.reset()
        episode_reward = 0
        episode_loss = 0
        steps = 0

        while True:
            action = agent.select_action(state)
            next_state, reward, done, info = env.step(action)
            agent.store_transition(state, action, reward, next_state, done)

            loss = agent.train_batch()
            episode_loss += loss
            episode_reward += reward
            steps += 1
            state = next_state

            if done:
                break

        history['episode_rewards'].append(episode_reward)
        history['episode_revenues'].append(env.episode_revenue)
        history['epsilons'].append(agent.epsilon)
        history['losses'].append(episode_loss / max(steps, 1))

        # Periodic evaluation
        if (episode + 1) % eval_interval == 0:
            rl_rewards, rl_revenues = evaluate_agent(agent, eval_episodes, seed + episode)
            bl_rewards, bl_revenues = evaluate_agent(baseline, eval_episodes, seed + episode)

            history['eval_episodes'].append(episode + 1)
            history['eval_rl_rewards'].append(np.mean(rl_rewards))
            history['eval_baseline_rewards'].append(np.mean(bl_rewards))
            history['eval_rl_revenues'].append(np.mean(rl_revenues))
            history['eval_baseline_revenues'].append(np.mean(bl_revenues))

            print(f"Episode {episode+1}/{num_episodes} | "
                  f"RL reward: {np.mean(rl_rewards):.1f} | "
                  f"Baseline reward: {np.mean(bl_rewards):.1f} | "
                  f"RL rev: ${np.mean(rl_revenues):.0f} | "
                  f"Base rev: ${np.mean(bl_revenues):.0f} | "
                  f"eps: {agent.epsilon:.3f}")

    return history, agent, baseline


def evaluate_agent(agent, num_episodes, seed_base):
    """Run agent greedily (no exploration) and collect metrics."""
    rewards = []
    revenues = []

    for i in range(num_episodes):
        env_eval = InferenceAuctionEnv(demand_regime='mixed', seed=seed_base + i)
        state = env_eval.reset()
        total_reward = 0

        while True:
            if hasattr(agent, 'select_action_greedy'):
                action = agent.select_action_greedy(state)
            else:
                action = agent.select_action(state)
            state, reward, done, info = env_eval.step(action)
            total_reward += reward
            if done:
                break

        rewards.append(total_reward)
        revenues.append(env_eval.episode_revenue)

    return rewards, revenues


# === Policy Analysis ===

def analyze_learned_policy(agent):
    """
    Show what action the RL agent selects for different demand conditions.
    Creates a table mapping demand state -> (price, precision).
    """
    print("\n" + "=" * 70)
    print("LEARNED POLICY ANALYSIS")
    print("=" * 70)

    test_conditions = [
        # (label, queue_pressure, mean_bid, std_bid, num_bids_norm, high_value_frac)
        ("Low demand, low bids",    0.3, 0.10, 0.05, 0.5, 0.10),
        ("Low demand, high bids",   0.3, 0.40, 0.15, 0.5, 0.60),
        ("Moderate demand",         1.0, 0.25, 0.10, 1.0, 0.35),
        ("High demand, low bids",   2.5, 0.15, 0.08, 2.0, 0.15),
        ("High demand, high bids",  2.5, 0.45, 0.20, 2.0, 0.70),
        ("Saturated, mixed bids",   4.0, 0.30, 0.15, 3.0, 0.40),
    ]

    print(f"\n{'Condition':<30} {'Price':>8} {'Precision':>10} {'Q-Value':>10}")
    print("-" * 62)

    for label, qp, mb, sb, nb, hvf in test_conditions:
        state = np.array([qp, mb, sb, nb, hvf, 0.5, 0.7, 1.0])
        q_values, _ = agent._forward(state)
        action = int(np.argmax(q_values))
        price, mode = ACTION_SPACE[action]

        print(f"{label:<30} ${price:>6.2f} {mode:>10} {q_values[action]:>10.1f}")

    # Also show static baseline for comparison
    baseline = StaticBaselineAgent()
    print(f"\n{'Static Baseline':<30} {'Price':>8} {'Precision':>10}")
    print("-" * 52)
    for label, qp, mb, sb, nb, hvf in test_conditions:
        state = np.array([qp, mb, sb, nb, hvf, 0.5, 0.7, 1.0])
        action = baseline.select_action(state)
        price, mode = ACTION_SPACE[action]
        print(f"{label:<30} ${price:>6.2f} {mode:>10}")

    print("\nExpected learned behavior:")
    print("- Low demand -> lower prices to attract volume (baseline stays at $0.30)")
    print("- High demand + high bids -> raise prices to capture surplus")
    print("- High demand + low bids -> lower precision to expand capacity")
    print("- Saturated -> highest prices + precision tradeoff")


# === Main Entry Point ===

def main():
    print("=" * 70)
    print("Czochralski Hub: RL Auctioneer Training")
    print("=" * 70)
    print(f"Facility: {CS3_COUNT} CS-3 systems, {PEAK_FACILITY_TPS/1e6:.0f}M TPS peak")
    print(f"Cost Floor: ${COST_FLOOR:.3f}/1M tokens (imported from generate_report.py)")
    print(f"Static Baseline: ${CLEARING_PRICE}/1M tokens")
    print(f"Action Space: {NUM_ACTIONS} actions ({len(PRICE_LEVELS)} prices x {len(PRECISION_MODES)} precisions)")
    print()

    os.makedirs('exports', exist_ok=True)

    # Train
    history, agent, baseline = train_dqn(num_episodes=2000, eval_interval=100)

    # Analyze learned policy
    analyze_learned_policy(agent)

    # Final comparison (100 episodes)
    print("\n" + "=" * 70)
    print("FINAL COMPARISON (100 episodes, mixed demand)")
    print("=" * 70)

    rl_rewards, rl_revenues = evaluate_agent(agent, 100, seed_base=9999)
    bl_rewards, bl_revenues = evaluate_agent(baseline, 100, seed_base=9999)

    print(f"\nRL Agent:      avg reward = {np.mean(rl_rewards):.1f}  avg revenue = ${np.mean(rl_revenues):.0f}/hr")
    print(f"Static Policy: avg reward = {np.mean(bl_rewards):.1f}  avg revenue = ${np.mean(bl_revenues):.0f}/hr")
    improvement = (np.mean(rl_revenues) - np.mean(bl_revenues)) / max(np.mean(bl_revenues), 1) * 100
    print(f"RL Improvement: {improvement:+.1f}% revenue")

    # Per-regime breakdown
    print("\nPer-Regime Breakdown:")
    print(f"{'Regime':<15} {'RL Revenue':>15} {'Static Revenue':>15} {'Improvement':>12}")
    print("-" * 60)

    for regime in ['low', 'moderate', 'saturated']:
        rl_rev_regime = []
        bl_rev_regime = []
        for i in range(50):
            env_r = InferenceAuctionEnv(demand_regime=regime, seed=7777 + i)
            state = env_r.reset()
            while True:
                action = agent.select_action_greedy(state)
                state, _, done, _ = env_r.step(action)
                if done:
                    break
            rl_rev_regime.append(env_r.episode_revenue)

            env_b = InferenceAuctionEnv(demand_regime=regime, seed=7777 + i)
            state = env_b.reset()
            while True:
                action = baseline.select_action(state)
                state, _, done, _ = env_b.step(action)
                if done:
                    break
            bl_rev_regime.append(env_b.episode_revenue)

        rl_avg = np.mean(rl_rev_regime)
        bl_avg = np.mean(bl_rev_regime)
        imp = (rl_avg - bl_avg) / max(bl_avg, 1) * 100
        print(f"{regime:<15} ${rl_avg:>13,.0f} ${bl_avg:>13,.0f} {imp:>+10.1f}%")

    # Save results
    results = {
        'training_episodes': len(history['episode_rewards']),
        'final_rl_avg_reward': float(np.mean(rl_rewards)),
        'final_baseline_avg_reward': float(np.mean(bl_rewards)),
        'final_rl_avg_revenue': float(np.mean(rl_revenues)),
        'final_baseline_avg_revenue': float(np.mean(bl_revenues)),
        'revenue_improvement_pct': float(improvement),
        'constants_source': 'generate_report.py (imported, not duplicated)',
    }

    with open('exports/rl_auctioneer_results.json', 'w') as f:
        json.dump(results, f, indent=2)
    print(f"\nResults saved to exports/rl_auctioneer_results.json")

    # Save training history
    serializable_history = {}
    for k, v in history.items():
        serializable_history[k] = [float(x) for x in v]

    with open('exports/rl_training_history.json', 'w') as f:
        json.dump(serializable_history, f, indent=2)
    print(f"Training history saved to exports/rl_training_history.json")


if __name__ == '__main__':
    main()
