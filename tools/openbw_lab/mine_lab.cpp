// Runs a lab map in OpenBW without a window and records every worker frame by frame, with the state
// BWAPI does not show (docs/decisions/0069). Built by build.ps1 against an OpenBW checkout.
//
// Usage: mine_lab <mpq folder> <scenario.chk> <setup.txt> <frames> <seed> <track.csv> [swap]
// swap gives the Command Center the size of the Nexus and the other way round.
// scenario.chk is the map's inner file: the lab maps store it uncompressed, which OpenBW cannot read.
// setup.txt holds "P <patch id> <x> <y>" and "W <worker id> <x> <y> <patch id>" lines.

#include <cstdio>
#include <fstream>
#include <iterator>
#include <map>
#include <memory>
#include <sstream>
#include <string>
#include <vector>

#include "bwgame.h"
#include "actions.h"

using namespace bwgame;

namespace {

// A BWAPI command given after frame f acts in the second step after it (events.csv of S51).
constexpr int CommandLatency = 2;
constexpr int CommandCooldown = 8;

struct Worker {
	int id;
	int patch;
	unit_t* unit;
	int last_command = -1000;
};

struct Command {
	int frame;
	unit_t* unit;
	unit_t* target;
};

std::string order_name(Orders id) {
	switch (id) {
	case Orders::Guard: return "Guard";
	case Orders::PlayerGuard: return "PlayerGuard";
	case Orders::Harvest1: return "Harvest1";
	case Orders::MoveToMinerals: return "MoveToMinerals";
	case Orders::WaitForMinerals: return "WaitForMinerals";
	case Orders::MiningMinerals: return "MiningMinerals";
	case Orders::ReturnMinerals: return "ReturnMinerals";
	case Orders::ResetCollision: return "ResetCollision";
	case Orders::ResetHarvestCollision: return "ResetHarvestCollision";
	default: return "Order" + std::to_string((int)id);
	}
}

} // namespace

int main(int argc, char** argv) {
	if (argc != 7 && argc != 8) {
		std::fprintf(stderr, "usage: mine_lab <mpq folder> <map> <setup> <frames> <seed> <track.csv> [swap]\n");
		return 2;
	}
	try {
		int frames = std::atoi(argv[4]);
		game_player player{a_string(argv[1])};
		state& st = player.st();
		game_load_functions loader(st);
		std::ifstream chk(argv[2], std::ios::binary);
		std::vector<char> map((std::istreambuf_iterator<char>(chk)), std::istreambuf_iterator<char>());
		loader.load_map_data((uint8_t*)map.data(), map.size(), [&]() {
			if (argc == 8) {
				auto* cc = loader.get_unit_type(UnitTypes::Terran_Command_Center);
				auto* nexus = loader.get_unit_type(UnitTypes::Protoss_Nexus);
				std::swap(cc->dimensions, nexus->dimensions);
			}
			st.lcg_rand_state = (uint32_t)std::atoi(argv[5]);
			// The lobby fills the slots in the real game: the bot holds slot 0, the race is only a label here.
			st.players[0].controller = player_t::controller_occupied;
			st.players[0].race = race_t::terran;
			st.players[1].controller = player_t::controller_occupied; // OpenBW has no computer AI
			st.players[1].race = race_t::terran;
		}, false);

		action_state action_st;
		action_functions funcs(st, action_st);

		std::map<int, unit_t*> patches;
		std::map<const unit_t*, int> patch_ids;
		std::vector<Worker> workers;
		auto at = [&](int x, int y) -> unit_t* {
			for (unit_t* u : ptr(st.visible_units))
				if (u->sprite->position == xy(x, y)) return u;
			return nullptr;
		};
		std::ifstream setup(argv[3]);
		for (std::string line; std::getline(setup, line);) {
			std::istringstream in(line);
			char kind;
			int id, x, y, patch = 0;
			if (!(in >> kind >> id >> x >> y)) continue;
			unit_t* u = at(x, y);
			if (!u) {
				std::fprintf(stderr, "no unit at %d,%d for line: %s\n", x, y, line.c_str());
				for (unit_t* v : ptr(st.visible_units))
					std::fprintf(stderr, "  type %d owner %d at %d,%d\n", (int)v->unit_type->id, v->owner, v->sprite->position.x, v->sprite->position.y);
				return 1;
			}
			if (kind == 'P') {
				patches[id] = u;
				patch_ids[u] = id;
			} else {
				in >> patch;
				workers.push_back({id, patch, u});
			}
		}
		std::printf("%d patches, %d workers, owner %d\n", (int)patches.size(), (int)workers.size(), workers.at(0).unit->owner);

		std::FILE* out = std::fopen(argv[6], "w");
		if (!out) return 1;
		std::fprintf(out, "run_id,frame,worker_id,patch_id,x,y,vx,vy,angle,order,order_timer,target_id,carrying,"
			"move_x,move_y,order_x,order_y,flags,waypoint_x,waypoint_y,queue,queue_unk7,movement_state,status,"
			"main_timer,exact_x,exact_y,speed\n");

		std::vector<Command> pending;
		for (int frame = 0; frame <= frames; ++frame) {
			for (auto& w : workers) {
				unit_t* u = w.unit;
				bool carrying = (u->carrying_flags & 2) != 0;
				Orders order = u->order_type->id;
				auto target = patch_ids.find(u->order_target.unit);
				int target_id = target == patch_ids.end() ? -1 : target->second;
				std::string queue, unk7;
				for (auto& q : u->order_queue) {
					queue += (queue.empty() ? "" : ";") + order_name(q.order_type->id);
					unk7 += q.order_type->unk7 ? '1' : '0';
				}
				std::fprintf(out, "openbw,%d,%d,%d,%d,%d,%.4f,%.4f,0,%s,%d,%d,%d,%d,%d,0,0,%d,%d,%d,%s,%s,%d,%u,%d,%.4f,%.4f,%.4f\n",
					frame, w.id, w.patch, u->sprite->position.x, u->sprite->position.y,
					u->velocity.x.raw_value / 256.0, u->velocity.y.raw_value / 256.0,
					order_name(order).c_str(), u->order_process_timer, target_id, carrying ? 1 : 0,
					u->move_target.pos.x, u->move_target.pos.y, u->movement_flags,
					u->next_movement_waypoint.x, u->next_movement_waypoint.y, queue.c_str(), unk7.c_str(),
					u->movement_state, (unsigned)u->status_flags, u->main_order_timer,
					u->exact_position.x.raw_value / 256.0, u->exact_position.y.raw_value / 256.0,
					u->current_speed.raw_value / 256.0);

				// The bot's lock: send the worker back when the game points it at another field.
				bool idle = order == Orders::PlayerGuard || order == Orders::Guard;
				bool strayed = (order == Orders::MoveToMinerals || order == Orders::WaitForMinerals) && target_id != w.patch;
				if (!carrying && (idle || strayed) && frame - w.last_command >= CommandCooldown) {
					pending.push_back({frame + CommandLatency, u, patches.at(w.patch)});
					w.last_command = frame;
				}
			}
			for (auto& c : pending) {
				if (c.frame != frame + 1) continue;
				funcs.action_select(c.unit->owner, c.unit);
				funcs.action_order(c.unit->owner, funcs.get_order_type(Orders::Harvest1), c.target->sprite->position, c.target, nullptr, false);
			}
			player.next_frame();
		}
		std::fclose(out);
		int owner = workers.at(0).unit->owner;
		std::printf("gathered %d\n", st.total_minerals_gathered[owner]);
	} catch (const std::exception& e) {
		std::fprintf(stderr, "error: %s\n", e.what());
		return 1;
	}
	return 0;
}
