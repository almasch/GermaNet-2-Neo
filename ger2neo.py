import psycopg2
from progress.bar import Bar
from string import Template

from storage.FileStorage import FileStorage
from storage.NeoStorage import NeoStorage

from config import settings

def format(a):
    result = ""
    for key in a:
        if a[key] is not None:
            if type(a[key]) is int or type(a[key]) is bool:
                result += f'{key}: {a[key]}, '
            else:
                value = a[key].replace('"', " ").replace("'", " ")
                result += f'{key}: "{value}", '
    result = result[0:-2]
    return f'{{{result}}}'


def sid(value):
    return "s" + str(value)


def lid(value):
    return "l" + str(value)


def parse_rel(raw):
    """Convert rows from con_rel_table of germanet postgres-db a python dict."""
    name, direction, inverse, transitive, from_synset_id, to_synset_id = raw
    return {"name": name.upper(),
            "direction": direction,
            "inverse": inverse,
            "transitive": transitive,
            "from_synset_id": int(from_synset_id),
            "to_synset_id": int(to_synset_id)
            }


def parse_lex_rel(raw):
    name, direction, inverse, from_lex_unit_id, to_lex_unit_id = raw
    return {"name": name,
            "direction": direction,
            "inverse": inverse,
            "from_lex_unit_id": from_lex_unit_id,
            "to_lex_unit_id": to_lex_unit_id
            }


def parse_synsets(row):
    synset_id, word_class, word_category, paraphrase, comment = row
    return ( {"synset_id": synset_id,
             "word_class": word_class,
             "word_category": word_category,
             "paraphrase": paraphrase,
             "synset_comment": comment
             })

def parse_lexunit(row):
    lexunit_id, orth_form, named_entity, artificial, old_orth_form, old_orth_var, orth_var, comment = row
    return ({"lexunit_id": lexunit_id,
             "orth_form": orth_form,
             "named_entity": named_entity,
             "artificial": artificial,
             "old_orth_form": old_orth_form,
             "old_orth_var": old_orth_var,
             "orth_var": orth_var,
             "comment": comment})


progress_suffix = "%(remaining)d/%(max)d %(eta_td)s"

def execute_create_synsets(target):

    sql_synset_values = "synset_table.id, word_class, word_category, paraphrase, comment"
    sql_synset_template = "select $select from synset_table \
            join word_class_table on synset_table.word_class_id=word_class_table.id \
            join word_category_table on synset_table.word_category_id=word_category_table.id"
    sql_synset_query = Template(sql_synset_template)


    with psycopg2.connect(database = settings.germanet_db,
                          host = settings.germanet_host,
                          user = settings.germanet_user,
                          password = settings.germanet_password,
                          port = settings.germanet_port) as conn:

        cursor = conn.cursor()

        steps = 200
        cursor.execute(sql_synset_query.substitute(select="count(*)"))
        max_steps = cursor.fetchone()[0] / steps

        # IMPORTANT TO SPEED UP THE IMPORT
        target.store("create constraint syn_id IF NOT EXISTS for (n:Synset) require  n.synset_id is unique")

        progress = Bar('Synsets', max=max_steps, width=80, suffix=progress_suffix)

        cursor.execute(sql_synset_query.substitute(select=sql_synset_values))
        rows = cursor.fetchmany(steps)
        while len(rows) > 0:
            progress.next()
            q = f'with ['
            for row in rows:
                synset = parse_synsets(row)
                q += f'{format(synset)}'
                q += ","

            q = q[:-1]
            q += "] as data unwind data as row "
            q += f'create (nn:Synset) set nn += row ;'
            target.store(q)

            rows = cursor.fetchmany(steps)

        progress.finish()


def execute_create_lexunits(target):

    sql_lexunit_values = "id, orth_form, named_entity, artificial, old_orth_form, old_orth_var, orth_var, comment"
    sql_lexunit_template = "select $select from lex_unit_table"
    sql_lexunit_query = Template(sql_lexunit_template)

    with psycopg2.connect(database = settings.germanet_db,
                          host = settings.germanet_host,
                          user = settings.germanet_user,
                          password = settings.germanet_password,
                          port = settings.germanet_port) as conn:

        cursor = conn.cursor()

        steps = 200
        cursor.execute(sql_lexunit_query.substitute(select="count(*)"))
        max_steps = cursor.fetchone()[0] / steps

        # IMPORTANT TO SPEED UP THE IMPORT
        target.store("create constraint lex_id IF NOT EXISTS for (n:LexUnit) require  n.lexunit_id is unique")

        progress = Bar('Lexunits', max=max_steps, width=80, suffix=progress_suffix)

        cursor.execute(sql_lexunit_query.substitute(select=sql_lexunit_values))
        rows = cursor.fetchmany(steps)
        while len(rows) > 0:
            progress.next()
            q = f'with ['
            for row in rows:
                lexunit = parse_lexunit(row)
                q += f'{format(lexunit)}'
                q += ","

            q = q[:-1]
            q += "] as data unwind data as row "
            q += f'create (nn:LexUnit) set nn += row ;'
            target.store(q)

            rows = cursor.fetchmany(steps)

        progress.finish()


def execute_create_syn_lex_relations(target):

    with psycopg2.connect(database = settings.germanet_db,
                          host = settings.germanet_host,
                          user = settings.germanet_user,
                          password = settings.germanet_password,
                          port = settings.germanet_port) as conn:

        cursor = conn.cursor()

        steps = 20
        cursor.execute("select count(*) from lex_unit_table")
        max_steps = cursor.fetchone()[0] / steps

        progress = Bar('Belongs', max=max_steps, width=80, suffix=progress_suffix)

        cursor.execute("select id, synset_id from lex_unit_table")
        rows = cursor.fetchmany(steps)
        while len(rows) > 0:
            progress.next()
            q = f'with ['
            for row in rows:
                lex_id, syn_id = row
                q += f'{{lex_id:{lex_id}, syn_id: {syn_id}}}'
                q += ","

            q = q[:-1]
            q += "] as data unwind data as row "
            q += f'match (s:Synset) where s.synset_id=row.syn_id '
            q += f'match (l:LexUnit) where l.lexunit_id=row.lex_id '
            q += f'create (l)-[:BELONGS_TO]->(s);'

            target.store(q)
            rows = cursor.fetchmany(steps)

        progress.finish()


def execute_synsets_relation(target, rel_type):
    """create relation between synsets"""

    sql_con_rel_values = "name, direction, inverse,transitive, from_synset_id, to_synset_id"
    sql_con_rel_template = f"select $select from con_rel_table \
                    join con_rel_type_table on con_rel_table.rel_type_id=con_rel_type_table.id  \
                    where name = '{rel_type}' "
    sql_con_rel_query = Template(sql_con_rel_template)

    with psycopg2.connect(database = settings.germanet_db,
                          host = settings.germanet_host,
                          user = settings.germanet_user,
                          password = settings.germanet_password,
                          port = settings.germanet_port) as conn:

        cursor = conn.cursor()

        steps = 100
        cursor.execute(sql_con_rel_query.substitute(select="count(*)"))
        max_steps = cursor.fetchone()[0] /steps

        progress = Bar(rel_type.upper(), max=max_steps,  width=80, suffix=progress_suffix)
        cursor.execute(sql_con_rel_query.substitute(select=sql_con_rel_values))

        rows = cursor.fetchmany(steps)
        while len(rows) > 0:
            progress.next()

            q = f'with ['
            for row in rows:
                relations = parse_rel(row)
                q += f'{format(relations)}'
                q += ","

            q = q[:-1]
            q += "] as data unwind data as row "
            q += "match (from_syn:Synset {synset_id: row.from_synset_id}) "
            q += "match (to_syn:Synset {synset_id: row.to_synset_id}) "
            q += f"create (from_syn)-[:{rel_type.upper()}]->(to_syn);"

            target.store(q)

            rows = cursor.fetchmany(steps)

        progress.finish()


def execute_lex_relations(target):
    """create relations between lexunits"""

    sql_lexunit_rel_values = "name, direction, inverse, from_lex_unit_id, to_lex_unit_id"
    sql_lexunit_rel_template = "select $select from lex_rel_table \
            join lex_rel_type_table on lex_rel_table.rel_type_id=lex_rel_type_table.id " # where from_lex_unit_id < 1000
    sql_lexunit_rel_query = Template(sql_lexunit_rel_template)

    with psycopg2.connect(database = settings.germanet_db,
                          host = settings.germanet_host,
                          user = settings.germanet_user,
                          password = settings.germanet_password,
                          port = settings.germanet_port) as conn:

        cursor = conn.cursor()

        cursor.execute(sql_lexunit_rel_query.substitute(select="count(*)"))
        count = cursor.fetchone()[0]

        cursor.execute(sql_lexunit_rel_query.substitute(select=sql_lexunit_rel_values))
        row = cursor.fetchone()
        progress = Bar('LexRel', max=count,  width=80, suffix=progress_suffix)
        while row is not None:
            lex_relation = parse_lex_rel(row)
            from_lex = lex_relation["from_lex_unit_id"]
            to_lex = lex_relation["to_lex_unit_id"]
            rel_type = lex_relation["name"].upper()

            q = f'match (from_lex:LexUnit {{lexunit_id: {from_lex}}}) match (to_lex:LexUnit {{lexunit_id: {to_lex}}})'
            q = q + f'merge (from_lex)-[:{rel_type}]->(to_lex) '




            if lex_relation["direction"] != "one":
                inverse_type = lex_relation["inverse"].upper()
                q = q + f'merge (to_lex)-[:{inverse_type}]->(from_lex);'
            else:
                q = q + ";"

            target.store(q)

            row = cursor.fetchone()
            progress.next()
        progress.finish()


if __name__ == '__main__':
    s = NeoStorage(settings.neo4j_url)

    #s = FileStorage("/tmp/neo.cypher")
    s.store("match(n) detach delete n")
    execute_create_synsets(s)
    execute_create_lexunits(s)
    execute_create_syn_lex_relations(s)
    execute_synsets_relation(s, "has_hypernym")
    execute_synsets_relation(s, "has_substance_meronym")
    execute_synsets_relation(s, "has_component_meronym")
    execute_synsets_relation(s, "has_portion_meronym")
    execute_synsets_relation(s, "has_member_meronym")
    execute_synsets_relation(s, "is_related_to")


    #execute_lex_relations(s)
    s.close()
    print("Fertig")
