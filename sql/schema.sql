-- Relational schema for the FIFA World Cup 2022 assignment.
-- Written in portable SQL: it runs unchanged on SQLite (the default) and MySQL 8.
-- Lookup tables come first so the foreign keys in `matches` and `players` resolve.

CREATE TABLE stadiums (
    venue     VARCHAR(80) PRIMARY KEY,
    host_city VARCHAR(80) NOT NULL
);

CREATE TABLE population (
    country    VARCHAR(80) PRIMARY KEY,
    population BIGINT
);

CREATE TABLE capitals (
    country VARCHAR(80) PRIMARY KEY,
    capital VARCHAR(80)
);

CREATE TABLE winners (
    year           INTEGER PRIMARY KEY,
    winner_country VARCHAR(80) NOT NULL,
    host           VARCHAR(80)
);

CREATE TABLE managers (
    year           INTEGER PRIMARY KEY,
    manager_name   VARCHAR(120) NOT NULL,
    winner_country VARCHAR(80) NOT NULL
);

-- One row per country, not per match: the cleaning step picks the captain of the country's
-- first match. Without this table every captain question needs the home/away union by hand.
CREATE TABLE captains (
    country    VARCHAR(80) PRIMARY KEY,
    captain    VARCHAR(120) NOT NULL,
    first_name VARCHAR(80),
    last_name  VARCHAR(80)
);

CREATE TABLE matches (
    match_id         INTEGER PRIMARY KEY,
    match_date       VARCHAR(10) NOT NULL,
    kickoff          VARCHAR(16),
    home_team        VARCHAR(80) NOT NULL,
    away_team        VARCHAR(80) NOT NULL,
    home_goals       INTEGER NOT NULL,
    away_goals       INTEGER NOT NULL,
    score            VARCHAR(10) NOT NULL,
    penalty_shootout BOOLEAN NOT NULL,
    venue            VARCHAR(80) NOT NULL,
    attendance       INTEGER,
    home_captain     VARCHAR(120),
    away_captain     VARCHAR(120),
    home_manager     VARCHAR(120),
    away_manager     VARCHAR(120),
    FOREIGN KEY (venue) REFERENCES stadiums (venue)
);

CREATE TABLE players (
    player         VARCHAR(120) NOT NULL,
    first_name     VARCHAR(80),
    last_name      VARCHAR(80),
    country        VARCHAR(80) NOT NULL,
    club           VARCHAR(120),
    position       VARCHAR(20),
    birth_year     INTEGER,
    matches_played INTEGER NOT NULL,
    minutes        INTEGER NOT NULL,
    goals          INTEGER NOT NULL,
    assists        INTEGER NOT NULL,
    yellow_cards   INTEGER NOT NULL,
    red_cards      INTEGER NOT NULL,
    PRIMARY KEY (player, country)
);

CREATE INDEX idx_matches_venue ON matches (venue);
CREATE INDEX idx_matches_home ON matches (home_team);
CREATE INDEX idx_matches_away ON matches (away_team);
CREATE INDEX idx_players_country ON players (country);
