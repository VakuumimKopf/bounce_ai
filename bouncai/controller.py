
# Enum defining valid actions for the controller
from enum import Enum

import pygame
import random
import numpy as np

# Define valid actions
class Actions(Enum):
    LEFT = 0
    RIGHT = 1

class ManualController:
    def __init__(self):
        pass

    def control(self, state):
        # process keypresses
        key = pygame.key.get_pressed()
        action = None  # Default action
        if key[pygame.K_a]:
            action = Actions.LEFT
        if key[pygame.K_d]:
            action = Actions.RIGHT
        return action  # Return the action instead of not using it

class AIController:

    WIDTH = 480
    HEIGHT = 480
    MAXVELOCITY = 20

    def __init__(self, train = True):

        # parameter anzahl zur übergabe
        self.number_platforms = 10
        self.number_enemies = 1
        self.number_wind = 1
        self.velocity = 1

        self.input_dim = self.number_platforms * 2 + self.number_enemies * 2 + self.number_wind * 2 + self.velocity
        self.output_dim = 3
        self.DQLAGENT = DQNAgent(self.input_dim, self.output_dim)
        
        # laufzeitparameter
        self.TRAIN = train
        self.action = 2
        self.state = [1] * self.input_dim
        self.epsilon = self.DQLAGENT.EPSILON_START
        self.died_last_round = False
        self.hit_platform_last_round = False
        self.last_score = 0 
        self.highscore = 0

    def hitplatform(self):
        self.hit_platform_last_round = True

    def died(self):
        self.died_last_round = True

    def distance(self, object_a, object_b):

        return round(np.sqrt((object_a.x - object_b.x)**2 + (object_a.y - object_b.y)**2))

    def choose_object(self, player, objects, number):
        sorted_platforms = sorted(objects, key=lambda p: self.distance(p, player))
        top_n = sorted_platforms[:number]
        
        exp = []
        for i in range(number):
            if i < len(top_n):
                # RELATIVE Distanz berechnen
                exp.append((top_n[i].x - player.x) / self.WIDTH)
                exp.append((top_n[i].y - player.y) / self.HEIGHT)
            else:
                # Neutraler Wert (weit weg)
                exp.extend([1, 1]) 
        return exp

    def control(self, state):

        reward = -0.01
        done = False

        player = state['player']
        platforms = state['platforms']
        enemies = state['enemies']
        winds = state['winds']
        score = state['score'] 
        velocity = state['velocity']

        # erstelle aktuellen state des spieles 
        state = self.choose_object(player, platforms, self.number_platforms)
        state.append(velocity / self.MAXVELOCITY)
        state.extend(self.choose_object(player, winds, self.number_wind))
        state.extend(self.choose_object(player, enemies, self.number_enemies))

        if self.hit_platform_last_round is True:
            reward += 1
            self.hit_platform_last_round = False

        if self.died_last_round is True:
            reward += -1.5
            done = True
            self.died_last_round = False
            self.epsilon = max(self.DQLAGENT.EPSILON_END, self.epsilon * self.DQLAGENT.EPSILON_DECAY)
            print(self.epsilon)

        self.DQLAGENT.store_transition(self.state, self.action, reward, state, done)

        self.DQLAGENT.optimize_model()

        action = self.DQLAGENT.select_action(state, self.epsilon)

        self.action = action
        self.state = state
        self.last_score = score

        #save_highscore(reward)

        if action == 0:
            return Actions.LEFT
        elif action == 1:
            return Actions.RIGHT
        elif action == 2:
            return None
        else: raise ValueError("Fehlerhafte Action von DQL erhalten")

import torch
import torch.nn as nn
import torch.optim as optim
import numpy as np
import random
from collections import deque
import os
import csv

# --- Das Modell ---
class DQN(nn.Module):

    def __init__(self, input_dim, output_dim):
        super(DQN, self).__init__()
        self.fc1 = nn.Linear(input_dim, 128)
        self.fc2 = nn.Linear(128, 128)
        self.fc3 = nn.Linear(128, output_dim)
    
    def forward(self, x):
        x = torch.relu(self.fc1(x))
        x = torch.relu(self.fc2(x))
        return self.fc3(x)

# --- Der Agent ---
class DQNAgent:

    GAMMA = 0.99
    LEARNING_RATE = 0.001
    MEMORY_SIZE = 100000
    BATCH_SIZE = 128
    EPSILON_START = 1.0
    EPSILON_END = 0.01
    EPSILON_DECAY = 0.995

    def __init__(self, input_dim, output_dim):
        self.input_dim = input_dim
        self.output_dim = output_dim

        self.policy_net = DQN(input_dim, output_dim)
        self.target_net = DQN(input_dim, output_dim)

        self.target_net.load_state_dict(self.policy_net.state_dict())
        self.target_net.eval()

        self.optimizer = optim.Adam(self.policy_net.parameters(), lr=self.LEARNING_RATE)
        self.memory = deque(maxlen=self.MEMORY_SIZE)
        self.epsilon = self.EPSILON_START
        self.steps_done = 0 

    def select_action(self, state, epsilon):

        # Epsilon-Greedy Strategie
        if random.random() < epsilon:
            return random.randint(0, self.output_dim - 1)
        
        else:
            state = torch.FloatTensor(state).unsqueeze(0)
            q_values = self.policy_net(state)
            return torch.argmax(q_values).item()

    def store_transition(self, state, action, reward, next_state, done):
        self.memory.append((state, action, reward, next_state, done))

    def optimize_model(self):
        if len(self.memory) < self.BATCH_SIZE:
            return

        # Mini-Batch ziehen
        batch = random.sample(self.memory, self.BATCH_SIZE)
        states, actions, rewards, next_states, dones = zip(*batch)

        states = torch.FloatTensor(np.array(states))
        actions = torch.LongTensor(actions).unsqueeze(1)
        rewards = torch.FloatTensor(rewards)
        next_states = torch.FloatTensor(np.array(next_states))
        dones = torch.FloatTensor(dones)

        # Aktuelle Q-Werte berechnen
        q_values = self.policy_net(states).gather(1, actions).squeeze(-1)

        # In optimize_model (Änderung bei der Target-Berechnung):
        with torch.no_grad():
            # 1. Beste Aktion mit Policy Net wählen
            best_actions = self.policy_net(next_states).argmax(1).unsqueeze(1)
            # 2. Wert dieser Aktion mit Target Net bewerten
            next_q_values = self.target_net(next_states).gather(1, best_actions).squeeze(-1)
            target_q_values = rewards + self.GAMMA * next_q_values * (1 - dones)

        # In DQNAgent.optimize_model:
        criterion = nn.SmoothL1Loss() # Das ist der Huber Loss in PyTorch
        loss = criterion(q_values, target_q_values)
        self.optimizer.zero_grad()
        loss.backward()
        self.optimizer.step()

        # In optimize_model statt dem harten if-Block am Ende:
        tau = 0.005
        for target_param, policy_param in zip(self.target_net.parameters(), self.policy_net.parameters()):
            target_param.data.copy_(tau * policy_param.data + (1.0 - tau) * target_param.data)

def save_highscore(score, filename="rewards.csv"):
    # 1. Bestimme die nächste ID
    next_id = 1
    file_exists = os.path.isfile(filename)
    
    if file_exists:
        with open(filename, mode='r', encoding='utf-8') as file:
            # Wir zählen die Zeilen (minus Header), um die nächste ID zu finden
            reader = csv.reader(file)
            data = list(reader)
            if len(data) > 1: # Falls mehr als nur der Header drin ist
                next_id = len(data) # Da der Header Zeile 0 ist, ist len(data) die nächste ID

    # 2. Schreibe den nummerierten Eintrag
    with open(filename, mode='a', newline='', encoding='utf-8') as file:
        writer = csv.writer(file)
        
        # Header schreiben, falls die Datei neu ist
        if not file_exists:
            writer.writerow(["ID", "Score"])
            
        writer.writerow([next_id, score])
    