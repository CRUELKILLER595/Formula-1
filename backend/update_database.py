"""Unified data update runner for the completed Formula 1 project."""
import argparse
from datetime import date


def main():
    parser = argparse.ArgumentParser(description='Update Formula 1 project data.')
    parser.add_argument('--jobs', nargs='+', choices=[
        'standings', 'news', 'schedule', 'race-results', 'elo', 'embeddings', 'all'
    ], default=['standings', 'news', 'schedule'])
    parser.add_argument('--start-year', type=int, default=2014)
    parser.add_argument('--end-year', type=int, default=date.today().year)
    parser.add_argument('--refresh-cache', action='store_true')
    args = parser.parse_args()
    jobs = set(args.jobs)
    if 'all' in jobs:
        jobs = {'standings', 'news', 'schedule', 'race-results', 'elo', 'embeddings'}

    if 'standings' in jobs:
        from updates.update_standings import update_driver_standings, update_constructor_standings
        update_driver_standings(args.start_year, args.end_year)
        update_constructor_standings(args.start_year, args.end_year)
    if 'news' in jobs:
        from updates.update_news import update_news
        update_news()
    if 'schedule' in jobs:
        from updates.update_schedule import update_schedule
        update_schedule(args.start_year, args.end_year)
    if 'race-results' in jobs:
        from updates.update_race_results import update_race_results
        update_race_results(args.start_year, args.end_year, refresh=args.refresh_cache)
    if 'elo' in jobs:
        from updates.update_elo_from_results import update_elo_from_results
        update_elo_from_results(args.start_year, args.end_year)
    if 'embeddings' in jobs:
        from updates.update_embeddings import update_embeddings
        update_embeddings()

    print('Selected update jobs completed.')


if __name__ == '__main__':
    main()
