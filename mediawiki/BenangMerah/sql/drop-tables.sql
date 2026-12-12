-- Drops the tables of Benang Merah, and the note that update.php keeps of the
-- newest revision when it first made them, so that a later install starts
-- afresh. Run it after removeData.php, once the extension is out of
-- LocalSettings.php, as "Removing everything" in docs/runbook.md says:
--
--   php maintenance/run.php sql /path/to/BenangMerah/sql/drop-tables.sql
--
-- MediaWiki puts the wiki's table prefix in place of /*_*/, so the same file
-- works on MySQL and MariaDB, SQLite and PostgreSQL. TablesTest checks that it
-- drops every table in sql/tables.json.
DROP TABLE IF EXISTS /*_*/benangmerah_answer;
DROP TABLE IF EXISTS /*_*/benangmerah_reading;
DROP TABLE IF EXISTS /*_*/benangmerah_screening;
DELETE FROM /*_*/updatelog WHERE ul_key = 'BenangMerah-answers-start';
