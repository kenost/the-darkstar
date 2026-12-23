import copy
import unittest
from unittest.mock import patch
import publish

class KnowledgeFigureTests(unittest.TestCase):
    def setUp(self):
        self.entry={'title':'An instrument','description':'How it works','updated':'2026-12-23','aliases':['instrument'],'sections':[{'title':'Light path','paragraphs':['Incoming light reflects twice.'],'figure':{'name':'example.svg','alt':'Two mirrors.','caption':'A schematic showing the light path.'}}],'sources':[{'title':'Source','url':'https://example.org/source'}]}
    def test_valid_local_figure(self):
        publish.validate_knowledge_entry('instrument',self.entry)
    def test_rejects_external_or_path_traversal(self):
        for name in ['../bad.svg','https://bad.example/x.svg','bad.png','bad.svg?x=1']:
            bad=copy.deepcopy(self.entry);bad['sections'][0]['figure']['name']=name
            with self.assertRaises(ValueError):publish.validate_knowledge_entry('instrument',bad)
    def test_rejects_missing_caption(self):
        del self.entry['sections'][0]['figure']['caption']
        with self.assertRaises(ValueError):publish.validate_knowledge_entry('instrument',self.entry)
    def test_section_renders_only_existing_asset(self):
        with patch.dict(publish.KNOWLEDGE, {'instrument':self.entry}), patch('pathlib.Path.is_file',return_value=True):
            html=publish.render_knowledge('instrument')
        self.assertIn('assets/example.svg',html);self.assertIn('A schematic showing the light path.',html)

if __name__=='__main__':unittest.main()

class OptionalGenerationTests(unittest.TestCase):
    def test_planner_rejects_unsourced_quotes(self):
        import json
        from unittest.mock import patch
        from ops import knowledge_visuals as kv
        e={'sections':[{'title':'Optics','paragraphs':['The primary mirror reflects the light toward the secondary mirror.']}]}
        p={'visuals':[{'section':0,'prompt':'Show two correctly aligned mirrors','alt':'Two mirrors reflect light.','caption':'A schematic of two mirrors.','quote':'Invented unsupported statement.'}]}
        with patch.object(publish,'gateway_text',return_value=json.dumps(p)):
            self.assertEqual(kv.approved_plan(e),[])
    def test_worker_failure_is_optional(self):
        from unittest.mock import patch
        e={'slug':'sample','entry':{'sections':[{'title':'A','paragraphs':['B']} ]}}
        with patch.object(publish,'run_bounded_editorial_worker',side_effect=TimeoutError()):
            publish.add_optional_knowledge_figures(e,120)
        self.assertNotIn('figure',e['entry']['sections'][0])
    def test_invalid_figure_is_not_partially_committed(self):
        from unittest.mock import patch
        item={'slug':'sample','entry':{'title':'Sample','description':'Sample item','updated':'2026-12-23','aliases':['Sample'],'sources':[{'title':'x','url':'https://example.com'}],'sections':[{'title':'A','paragraphs':['B']} ]}}
        reply={'figures':[{'section':0,'figure':{'name':'../unsafe.svg','alt':'x','caption':'x'}}]}
        with patch.object(publish,'run_bounded_editorial_worker',return_value=reply): publish.add_optional_knowledge_figures(item,120)
        self.assertNotIn('figure',item['entry']['sections'][0])

class SafeWorkerOutputTests(unittest.TestCase):
    def entry(self):
        return {'slug':'sample','entry':{'title':'Sample','description':'Sample item','updated':'2026-12-23','aliases':['Sample'],'sources':[{'title':'x','url':'https://example.com'}],'sections':[{'title':'A','paragraphs':['B']}]}}
    def test_only_safe_worker_svg_is_installed(self):
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        item=self.entry(); name='knowledge-sample-0123456789ab.svg'
        data={'figures':[{'section':0,'figure':{'name':name,'alt':'A diagram','caption':'A schematic.'},'svg':'<svg xmlns="http://www.w3.org/2000/svg"><circle cx="5" cy="5" r="3"/></svg>'}]}
        with tempfile.TemporaryDirectory() as d, patch.object(publish,'SITE',Path(d)), patch.object(publish,'run_bounded_editorial_worker',return_value=data):
            publish.add_optional_knowledge_figures(item,120)
            self.assertTrue((Path(d)/'assets'/name).is_file())
            self.assertEqual(item['entry']['sections'][0]['figure']['name'],name)
    def test_script_attributes_rejected_before_publication(self):
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        item=self.entry(); name='knowledge-sample-0123456789ab.svg'
        data={'figures':[{'section':0,'figure':{'name':name,'alt':'A diagram','caption':'A schematic.'},'svg':'<svg onload="evil()"/>'}]}
        with tempfile.TemporaryDirectory() as d, patch.object(publish,'SITE',Path(d)), patch.object(publish,'run_bounded_editorial_worker',return_value=data):
            publish.add_optional_knowledge_figures(item,120)
            self.assertFalse((Path(d)/'assets'/name).exists())
            self.assertNotIn('figure',item['entry']['sections'][0])

class KnowledgeRelatedTests(unittest.TestCase):
    def test_related_library_links_exclude_self(self):
        from unittest.mock import patch
        a={'title':'Gaia','description':'Gaia observations','updated':'2026-12-23','aliases':['Gaia'],'sections':[{'title':'Orbit','paragraphs':['Gaia observed near the Sun–Earth Lagrange point.']}],'sources':[{'title':'NASA','url':'https://example.org'}]}
        b={'title':'Lagrange points','description':'Orbital points','updated':'2026-12-23','aliases':['Lagrange point','Lagrange points'],'sections':[{'title':'Points','paragraphs':['A spacecraft can orbit nearby.']}],'sources':[{'title':'NASA','url':'https://example.org'}]}
        with patch.dict(publish.KNOWLEDGE,{'gaia-test':a,'lagrange-test':b},clear=True): page=publish.render_knowledge('gaia-test')
        self.assertIn('knowledge/lagrange-test/',page)
        self.assertNotIn('knowledge/gaia-test/">Gaia</a>',page)

class GaiaLagrangeContentTests(unittest.TestCase):
    def test_gaia_geometry_and_history_in_curated_library(self):
        import json
        from pathlib import Path
        content=json.loads((Path(__file__).resolve().parents[1]/'knowledge.json').read_text())
        gaia=content['gaia']; prose=' '.join(p for s in gaia['sections'] for p in s['paragraphs'])
        self.assertIn('15 January 2025',prose)
        self.assertIn('no longer observing near L2',prose)
        self.assertIn('384,000 kilometres',prose)
        self.assertTrue(any(s.get('figure',{}).get('name')=='gaia-sun-earth-l2.svg' for s in gaia['sections']))
        self.assertIn('Lagrange point',content['lagrange-points']['aliases'])

class WebbDisambiguationTests(unittest.TestCase):
    def test_explicit_alias_and_contextual_short_name(self):
        entry={'aliases':['James Webb Space Telescope','JWST','Webb']}
        slug='james-webb-space-telescope'
        self.assertTrue(publish.knowledge_mentioned(slug,entry,'JWST observed an object.'))
        self.assertTrue(publish.knowledge_mentioned(slug,entry,'The team studied Webb’s high-redshift galaxy luminosities.'))
        self.assertFalse(publish.knowledge_mentioned(slug,entry,'Researcher Jane Webb calculated the figure.'))
