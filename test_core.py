"""Quick import and functional test for SpaceNet Navigator core modules."""
import sys
sys.path.insert(0, r'z:\Multi Objective trajectoy')

print("Testing core imports...")
from core.orbital_mechanics import hohmann_transfer, lambert_solver
from core.trajectory_generator import TrajectoryGenerator
from core.optimizer import NSGAIIOptimizer
from core.monte_carlo import MonteCarloSimulator
from core.explainer import TrajectoryExplainer
print("  Core: OK")

from data.planet_data import get_planet, get_planet_names
from data.mission_scenarios import get_scenario_names
print("  Data: OK")

from utils.report_generator import generate_pdf_report
from utils.logger import setup_logger
print("  Utils: OK")

result = hohmann_transfer(149.6e6, 227.9e6)
print("  Hohmann Earth->Mars: dv={} km/s, tof={} days".format(result['dv_total_kms'], result['tof_days']))

gen = TrajectoryGenerator()
cands = gen.generate('Earth', 'Mars', n_candidates=30, max_dv_kms=8.0, max_tof_days=350)
print("  Generated {} candidates".format(len(cands)))
assert len(cands) > 0, "No candidates generated!"

opt = NSGAIIOptimizer(population_size=30, n_generations=10)
pareto = opt.optimize(cands)
print("  Pareto front: {} solutions".format(len(pareto)))
assert len(pareto) > 0, "Empty Pareto front!"

mc = MonteCarloSimulator(n_simulations=100)
mc_results = mc.simulate(pareto, max_dv_kms=8.0, max_tof_days=350)
print("  Monte Carlo: {} results, robustness={:.3f}".format(len(mc_results), mc_results[0].robustness))

exp = TrajectoryExplainer()
exp.set_pareto_front(pareto)
text = exp.explain(pareto[0])
print("  Explainer: {} chars generated".format(len(text)))

mars = get_planet('Mars')
print("  Planet data: Mars a={} AU".format(mars['radius_au']))

names = get_scenario_names()
print("  Scenarios: {} loaded".format(len(names)))

print("\nALL TESTS PASSED!")
